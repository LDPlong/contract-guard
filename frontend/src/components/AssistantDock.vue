<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useReviewStore } from '@/stores/review'
import { askAssistant } from '@/api/assistant'
import { useAppStore } from '@/stores/app'
import type { LawRef } from '@/types'
import { ArrowUpRight, ChevronLeft, Send, Sparkles, X } from 'lucide-vue-next'

const props = defineProps<{ embedded?: boolean }>()
const emit = defineEmits<{ connect: [] }>()

interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  text: string
  refs: LawRef[]
  /** 越界拒答：用更淡的样式，不加"依据" */
  refused?: boolean
  pending?: boolean
  scope?: string
}

const route = useRoute()
const review = useReviewStore()
const app = useAppStore()

// 开合状态放全局：审查台里的内联入口也要能唤起它
const open = computed({
  get: () => app.assistantOpen,
  set: (value: boolean) => {
    app.assistantOpen = value
  },
})

// 审查页把入口内联进右栏了，右下角浮球会压住结论卡，那一页不显示
const showFloatButton = computed(() => !['review','compare','home'].includes(String(route.name)))
const input = ref('')
const sending = ref(false)
const stage = ref('')
const messages = ref<ChatMessage[]>([])
const scrollBox = ref<HTMLElement | null>(null)
const inputBox = ref<HTMLTextAreaElement | null>(null)
let seq = 0
let controller: AbortController | null = null

const generalOnly = ref(false)
const selected = computed(() => props.embedded
  ? review.document?.clauses.find(c => c.id === review.activeClauseId)
  : undefined)
const linked = computed(() => !!(props.embedded && review.document && review.masks?.confirmed && !generalOnly.value))
const scope = computed(() => {
  if (!linked.value) return '通用答疑'
  if (selected.value) return selected.value.clause_no || ('第 ' + selected.value.page_no + ' 页选段')
  return app.assistantContext ? '审查摘要' : '未选择条款'
})
const suggestions = computed(() => {
  if (linked.value && selected.value) {
    const prompts = ['能用大白话解释这一条吗？', '这一条有哪些风险？依据是什么？']
    if (review.document?.contract_type === 'lease') prompts.push('请试算当前条款的费用')
    return prompts
  }
  switch (props.embedded && review.document?.contract_type) {
    case 'lease': return ['押金在什么情况下可以扣？', '提前退租要承担哪些费用？', '房屋维修费一般由谁承担？']
    case 'labor': return ['试用期最长能约定多久？', '加班费是怎么规定的？', '竞业限制是什么意思？']
    case 'prepaid': return ['“概不退款”有效吗？', '商家停业后预付款能退吗？', '什么是格式条款？']
    default: return ['房东不退押金怎么办？', '试用期最长能约定多久？', '合同里写“概不退款”有效吗？']
  }
})
function connect() {
  generalOnly.value = false
  if (!review.masks) emit('connect')
}

const canSend = computed(() => input.value.trim().length > 0 && !sending.value)
const hasConversation = computed(() => messages.value.length > 0)

function scrollToBottom() {
  void nextTick(() => {
    const box = scrollBox.value
    if (box) box.scrollTop = box.scrollHeight
  })
}

function toggle(next = !open.value) {
  open.value = next
  if (!next && props.embedded) void nextTick(() => document.querySelector<HTMLButtonElement>('.ask-ai')?.focus())
}

/** 浮球入口：不携带上一份合同的上下文（那是审查页内联入口的职责） */
function openFromFloat() {
  app.openAssistant('')
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && open.value && !document.querySelector('dialog[open]')) toggle(false)
}

onMounted(() => {
  // ?ask=1 可直接唤起面板，方便从其他页面的「问一句」入口直达
  if (new URLSearchParams(window.location.search).has('ask')) open.value = true
  window.addEventListener('keydown', onKeydown)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  if (!props.embedded && open.value) document.body.classList.remove('overflow-hidden')
  controller?.abort()
})

watch(() => route.fullPath, () => {
  controller?.abort()
  messages.value = []
  input.value = ''
  app.closeAssistant()
})
watch(open, (value) => {
  if (!props.embedded) document.body.classList.toggle('overflow-hidden', value && window.innerWidth < 640)
  if (value) {
    generalOnly.value = false
    scrollToBottom()
    if (window.innerWidth >= 640) void nextTick(() => inputBox.value?.focus({ preventScroll: true }))
  }
})

async function send(text?: string) {
  const question = (text ?? input.value).trim()
  if (!question || sending.value) return

  input.value = ''
  messages.value.push({ id: ++seq, role: 'user', text: question, refs: [], scope: scope.value })
  const draft: ChatMessage = {
    id: ++seq,
    role: 'assistant',
    text: '',
    refs: [],
    pending: true,
  }
  messages.value.push(draft)
  const reply = messages.value[messages.value.length-1]
  sending.value = true
  stage.value = '检索法规'
  scrollToBottom()

  controller = new AbortController()
  const attach = linked.value
  try {
    const context = attach && !selected.value ? app.assistantContext : ''
    for await (const frame of askAssistant(question, context, controller.signal,
      attach ? review.document?.id : undefined, attach ? selected.value?.id : undefined,
      attach ? review.masks : undefined)) {
      if (frame.event === 'refs') {
        stage.value = '组织回答'
      } else {
        reply.text = frame.data.answer
        reply.refs = frame.data.refs ?? []
        reply.refused = !frame.data.scope_ok
        reply.pending = false
      }
      scrollToBottom()
    }
    if (reply.pending) throw new Error('回答中断，请重新提问。')
  } catch (error) {
    if ((error as Error)?.name === 'AbortError') return
    reply.pending = false
    reply.text = error instanceof Error ? error.message : '提问失败，请稍后再试。'
    reply.refused = true
  } finally {
    reply.pending = false
    sending.value = false
    stage.value = ''
    controller = null
    scrollToBottom()
  }
}

function onEnter(event: KeyboardEvent) {
  if (event.isComposing) return
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void send()
  }
}
</script>

<template>
  <!-- 入口：右下角印章式按钮，不抢页面视觉；审查页改用右栏内联入口 -->
  <button
    v-if="showFloatButton"
    type="button"
    class="fixed bottom-6 right-5 z-40 flex h-11 w-11 items-center justify-center border border-accent-deep bg-accent font-serif text-[15px] leading-none text-white shadow-[0_6px_18px_rgba(18,41,77,0.22)] transition-all hover:-translate-y-0.5 hover:bg-accent-deep print:hidden"
    :aria-label="open ? '收起答疑助手' : '打开答疑助手'"
    @click="open ? toggle(false) : openFromFloat()"
  >
    问
  </button>

  <aside
    v-if="open"
    class="ai-dock print:hidden"
    :class="embedded ? 'analysis-panel' : 'ai-drawer'"
    :role="embedded ? 'region' : 'dialog'"
    aria-label="AI 小助手"
  >
    <header class="analysis-toolbar between">
      <strong><Sparkles aria-hidden="true"/>AI 小助手</strong>
      <button type="button" class="back" :aria-label="embedded ? '返回风险分析' : '关闭'" @click="toggle(false)">
        <template v-if="embedded"><ChevronLeft/>返回分析</template>
        <X v-else/>
      </button>
    </header>

    <div v-if="embedded" class="scope between">
      <span>{{ scope }}{{ linked && selected ? ' · 已确认遮盖范围' : '' }}</span>
      <button v-if="linked" @click="generalOnly=true">切换通用答疑</button>
      <button v-else @click="connect">关联当前合同</button>
    </div>
    <div ref="scrollBox" class="conversation" role="log" aria-label="答疑记录">
      <div v-if="!hasConversation" class="welcome">
        <h2>{{ linked && selected ? '想了解这段条款的哪一点？' : '有什么合同问题想问？' }}</h2>
        <p v-if="linked && selected">我会结合所选条款和法规库回答。点击原文中的其他条款，即可切换提问对象。</p>
        <p v-else-if="linked">请先在合同原文中选一条，或直接提问。没有选中条款时，租赁费用试算会覆盖整份合同。</p>
        <p v-else>可以问我合同术语、条款风险和法条依据。通用答疑只发送你输入的问题，请勿填写敏感信息。</p>
        <button v-for="item in suggestions" :key="item" class="suggestion" type="button" @click="send(item)">
          {{ item }}<ArrowUpRight aria-hidden="true"/>
        </button>
      </div>

      <template v-for="message in messages" :key="message.id">
        <div v-if="message.role === 'user'" class="outgoing">
          <small v-if="embedded">{{ message.scope }}</small>
          <p>{{ message.text }}</p>
        </div>
        <div v-else class="incoming">
          <p v-if="message.pending" role="status">{{ stage || '思考中' }}…</p>
          <template v-else>
            <p :class="{dim:message.refused}">{{ message.text }}</p>
            <div v-if="message.refs.length" class="sources">
              <small>相关法条</small>
              <RouterLink v-for="law in message.refs" :key="law.chunk_id"
                :to="{name:'laws',query:{article:law.chunk_id}}" target="_blank" rel="noopener"
                :title="law.content">
                《{{ law.source }}》{{ law.article_no }} ↗
              </RouterLink>
            </div>
          </template>
        </div>
      </template>
    </div>

    <div class="composer">
      <div class="input-wrap">
        <textarea ref="inputBox" v-model="input" rows="2" maxlength="200" aria-label="输入合同问题"
          :placeholder="linked && selected ? '针对' + scope + '提问…' : '输入你的合同问题…'"
          @keydown="onEnter"/>
        <div class="between">
          <small>{{ input.length }}/200</small>
          <button type="button" class="send" :disabled="!canSend" @click="send()">
            <Send aria-hidden="true"/>{{ sending ? '回答中' : '发送' }}
          </button>
        </div>
      </div>
      <small>问题会发送至外部模型。AI 回答仅供参考，不构成法律意见。</small>
    </div>
  </aside>
</template>

<style scoped>
.ai-dock {
  --pad:clamp(14px,1.4vw,22px);
  color:var(--ink);
  background:white;
  font-size:15px;
  line-height:1.75;
  overflow-wrap:anywhere;
}
.ai-drawer {position:fixed;inset:0 0 0 auto;z-index:50;width:min(100%,420px);box-shadow:-10px 0 32px #15372e1a}
@media screen {
  .ai-dock {display:flex;flex-direction:column}
}
.ai-dock button {display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;cursor:pointer;font-size:14px}
.ai-dock button:disabled {cursor:default}
.ai-dock button svg {width:16px;height:16px}
.ai-dock .back {color:white;padding-inline:10px;border-radius:7px;background:#ffffff14}
.ai-dock .back:hover {background:#ffffff28}
.scope {flex:none;gap:6px;flex-wrap:wrap;padding:3px var(--pad);background:#eff6f1;color:var(--pine);font-size:13px}
.scope button {font-weight:600;text-decoration:underline;text-underline-offset:4px}
.conversation {min-height:0;flex:1;overflow:auto;scrollbar-width:thin;padding:var(--pad)}
.conversation>*+* {margin-top:16px}
.welcome h2 {font-size:21px;font-weight:700;margin-bottom:6px}
.welcome p {color:var(--dim);margin-bottom:18px;font-size:14px}
.ai-dock .suggestion {
  width:100%;
  justify-content:space-between;
  padding:10px 13px;
  margin:4px 0;
  text-align:left;
  border-radius:9px;
  border:1px solid #d7e1d9;
  color:var(--pine);
}
.suggestion:hover {background:#eff6f1}
.outgoing {display:flex;flex-direction:column;align-items:flex-end;gap:4px}
.incoming p,.outgoing p {white-space:pre-wrap}
.outgoing p {background:var(--pine);color:white;padding:9px 14px;max-width:90%;border-radius:12px 12px 2px 12px}
.sources {margin-top:10px;border-left:2px solid #96b3a3;padding-left:10px}
.sources a {display:block;padding-block:5px;font-size:14px;color:var(--pine);text-decoration:underline;text-underline-offset:3px}
.composer {flex:none;border-top:1px solid #e2e6df;padding:12px var(--pad)}
.input-wrap {border:1px solid #bdcec3;border-radius:10px;padding:10px 12px}
.input-wrap:focus-within {border-color:var(--pine);box-shadow:0 0 0 2px #14483c15}
.input-wrap textarea {display:block;width:100%;resize:none;outline:none;background:transparent}
.ai-dock .send {padding-inline:16px;background:var(--pine);color:white;border-radius:7px}
.ai-dock .send:enabled:hover {background:#206453}
.composer>small {display:block;font-size:12px;margin-top:7px}
@media(max-width:900px) {
  .ai-dock.analysis-panel {height:clamp(480px,74dvh,650px)}
  .input-wrap textarea {font-size:16px}
}
</style>
