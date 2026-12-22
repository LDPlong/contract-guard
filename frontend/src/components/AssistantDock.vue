<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useReviewStore } from '@/stores/review'
import { askAssistant } from '@/api/assistant'
import { useAppStore } from '@/stores/app'
import type { LawRef } from '@/types'
import { ArrowUpRight, Bot, Maximize2, Minimize2, Minus, Send, Sparkles, Trash2 } from 'lucide-vue-next'
import PrivacyPreview from '@/components/PrivacyPreview.vue'
import type { MaskPlan } from '@/api/review'
import { fitWindow, resizeWindow, type WindowBox } from '@/lib/assistant-window'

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

const open = computed(() => app.assistantOpen)
const launcher = ref<HTMLButtonElement>()
const preview = ref<InstanceType<typeof PrivacyPreview>>()
const expanded = ref(false)
const preferred = ref<WindowBox | null>(null)
const viewport = window.visualViewport
function measure() {
  return {
    x: viewport?.offsetLeft ?? 0,
    y: viewport?.offsetTop ?? 0,
    width: viewport?.width ?? window.innerWidth,
    height: viewport?.height ?? window.innerHeight,
  }
}
const view = ref(measure())
const box = computed(() => fitWindow(view.value, preferred.value, expanded.value))
const movable = computed(() => !expanded.value && view.value.width >= 640)
const windowStyle = computed(() => ({
  left: box.value.x + 'px', top: box.value.y + 'px',
  width: box.value.width + 'px', height: box.value.height + 'px',
}))
let drag: { id: number; x: number; y: number; start: WindowBox; resizing: boolean } | null = null

function begin(event: PointerEvent, resizing = false) {
  if (!movable.value || !event.isPrimary || event.button !== 0) return
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY, start: box.value, resizing }
}
function adjust(start: WindowBox, dx: number, dy: number, resizing: boolean) {
  preferred.value = resizing
    ? resizeWindow(start, view.value, dx, dy)
    : fitWindow(view.value, { ...start, x: start.x + dx, y: start.y + dy }, false)
}
function move(event: PointerEvent) {
  if (!drag || drag.id !== event.pointerId || !movable.value) return
  adjust(drag.start, event.clientX - drag.x, event.clientY - drag.y, drag.resizing)
}
function endDrag(event: PointerEvent) {
  if (drag?.id === event.pointerId) drag = null
}
function adjustByKey(event: KeyboardEvent) {
  if (!movable.value) return
  const dx = Number(event.key === 'ArrowRight') - Number(event.key === 'ArrowLeft')
  const dy = Number(event.key === 'ArrowDown') - Number(event.key === 'ArrowUp')
  if (!dx && !dy) return
  event.preventDefault()
  adjust(box.value, dx * 24, dy * 24, event.shiftKey)
}
function updateView() {
  view.value = measure()
}

const input = ref('')
const sending = ref(false)
const stage = ref('')
const messages = ref<ChatMessage[]>([])
const scrollBox = ref<HTMLElement | null>(null)
const inputBox = ref<HTMLTextAreaElement | null>(null)
let seq = 0
let controller: AbortController | null = null

const currentDoc = computed(() => route.name === 'review' && route.params.docId === review.document?.id
  ? review.document : null)
const selected = computed(() => currentDoc.value?.clauses.find(c => c.id === review.activeClauseId))
const linked = computed(() => !!(currentDoc.value && review.masks?.confirmed && app.assistantContext !== null))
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
  switch (currentDoc.value?.contract_type) {
    case 'lease': return ['押金在什么情况下可以扣？', '提前退租要承担哪些费用？', '房屋维修费一般由谁承担？']
    case 'labor': return ['试用期最长能约定多久？', '加班费是怎么规定的？', '竞业限制是什么意思？']
    case 'prepaid': return ['“概不退款”有效吗？', '商家停业后预付款能退吗？', '什么是格式条款？']
    default: return ['房东不退押金怎么办？', '试用期最长能约定多久？', '合同里写“概不退款”有效吗？']
  }
})
function connect() {
  if (review.masks?.confirmed) app.openAssistant('')
  else preview.value?.open()
}
function approve(masks: MaskPlan) {
  review.masks = masks
  app.openAssistant('')
}

const canSend = computed(() => input.value.trim().length > 0 && !sending.value)
const hasConversation = computed(() => messages.value.length > 0)

function scrollToBottom() {
  void nextTick(() => {
    const box = scrollBox.value
    if (box) box.scrollTop = box.scrollHeight
  })
}

function minimize() {
  drag = null
  app.closeAssistant()
  void nextTick(() => launcher.value?.focus({ preventScroll: true }))
}
function clearChat() {
  if (sending.value || !window.confirm('清空当前窗口的问答记录？')) return
  messages.value = []
  input.value = ''
  inputBox.value?.focus()
}
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && open.value && !event.isComposing && !document.querySelector('dialog[open]')) {
    if (expanded.value) expanded.value = false
    else minimize()
  }
}

onMounted(() => {
  if (route.query.ask != null) app.openAssistant()
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('resize', updateView)
  viewport?.addEventListener('resize', updateView)
  viewport?.addEventListener('scroll', updateView)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('resize', updateView)
  viewport?.removeEventListener('resize', updateView)
  viewport?.removeEventListener('scroll', updateView)
  controller?.abort()
})

// 路由变化时保留窗口和本标签页内的问答，只有显式关联才会附带合同。
watch(() => route.query.ask, ask => { if (ask != null) app.openAssistant() })
watch(open, value => {
  if (!value) return
  updateView()
  if (hasConversation.value) scrollToBottom()
  if (view.value.width >= 640) void nextTick(() => inputBox.value?.focus({ preventScroll: true }))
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
    const context = attach && !selected.value ? app.assistantContext ?? '' : ''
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
  <button v-if="!open" ref="launcher" class="ai-launch" type="button"
    aria-label="AI 小助手" title="打开 AI 小助手" @click="app.assistantOpen = true">
    <Bot aria-hidden="true"/>
    <span>AI 小助手</span>
    <i aria-hidden="true">{{ sending ? '···' : 'AI' }}</i>
  </button>

  <aside v-else class="ai-dock" :style="windowStyle" role="dialog" aria-label="AI 小助手"
    :class="{ expanded, movable, short: box.height < 460 }"
    @pointermove="move" @pointerup="endDrag" @lostpointercapture="endDrag" @pointercancel="endDrag">
    <header>
      <div class="titlebar" :tabindex="movable ? 0 : undefined"
        :title="movable ? '拖动标题栏移动窗口，也可使用方向键移动，按住 Shift 调整大小' : undefined"
        @pointerdown="begin($event)" @keydown="adjustByKey">
        <Bot aria-hidden="true"/>
        <strong>AI 小助手</strong>
      </div>
      <button v-if="hasConversation" type="button" title="清空对话" aria-label="清空对话"
        :disabled="sending" @click="clearChat"><Trash2/></button>
      <button type="button" :title="expanded ? '还原窗口' : '放大窗口'" :aria-label="expanded ? '还原窗口' : '放大窗口'"
        @click="expanded = !expanded"><Minimize2 v-if="expanded"/><Maximize2 v-else/></button>
      <button type="button" title="收起助手" aria-label="收起助手" @click="minimize"><Minus/></button>
    </header>
    <div v-if="movable" class="resize-grip" title="拖动调整大小" @pointerdown="begin($event,true)"/>
    <div v-if="currentDoc" class="scope between">
      <span>{{ scope }}{{ linked && selected ? ' · 已确认遮盖范围' : '' }}</span>
      <button v-if="linked" @click="app.assistantContext=null">切换通用答疑</button>
      <button v-else @click="connect">关联当前合同</button>
    </div>
    <div ref="scrollBox" class="conversation" role="log" aria-label="答疑记录">
      <div v-if="!hasConversation" class="welcome">
        <Sparkles class="welcome-icon" aria-hidden="true"/>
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
          <small>{{ message.scope }}</small>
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
  <PrivacyPreview v-if="open && currentDoc && !review.masks" :key="currentDoc.id" class="fp"
    ref="preview" :doc="currentDoc" @approve="approve"/>
</template>

<style scoped>
.ai-launch,.ai-dock {
  position:fixed;
  z-index:60;
  box-shadow:0 16px 50px #0d332934,0 3px 10px #0d33291a;
}
.ai-launch {
  right:max(16px,env(safe-area-inset-right));
  bottom:max(16px,env(safe-area-inset-bottom));
  width:54px;
  height:54px;
  display:flex;
  align-items:center;
  justify-content:center;
  background:var(--pine);
  color:#fff1cf;
  border-radius:50%;
  border:1px solid #ffffffa6;
  transition:transform .18s,background-color .18s;
}
.ai-launch svg {width:29px;height:29px;stroke-width:1.7}
.ai-launch span {
  position:absolute;
  right:calc(100% + 9px);
  white-space:nowrap;
  color:white;
  background:var(--pine);
  border-radius:8px;
  padding:6px 12px;
  font-size:14px;
  box-shadow:0 3px 14px #15372e20;
  opacity:0;
  pointer-events:none;
}
.ai-launch:hover,.ai-launch:focus-visible {transform:translateY(-2px);background:#216452}
.ai-launch:hover span,.ai-launch:focus-visible span {opacity:1}
.ai-launch i {
  position:absolute;
  right:-4px;
  bottom:-2px;
  width:24px;
  border-radius:10px;
  background:#f9e4ae;
  color:#174839;
  border:1px solid white;
  font:700 11px/16px Arial,sans-serif;
}
.ai-dock {
  --pad:clamp(16px,1.5vw,24px);
  display:flex;
  flex-direction:column;
  overflow:hidden;
  border-radius:18px;
  color:var(--ink);
  background:#fff;
  font-size:15px;
  line-height:1.75;
  overflow-wrap:anywhere;
  isolation:isolate;
}
.ai-dock header {
  display:flex;
  flex:none;
  align-items:center;
  padding:0 10px 0 0;
  background:linear-gradient(110deg,#113f35,#1b5748);
  color:white;
}
.titlebar {display:flex;align-items:center;gap:10px;flex:1;padding:15px 0 15px 22px;user-select:none}
.titlebar strong {font-size:17px}
.titlebar svg {width:28px;height:28px;color:#ffe2a9}
.movable .titlebar {cursor:grab;touch-action:none}
.movable .titlebar:active {cursor:grabbing}
.resize-grip {
  position:absolute;
  left:0;
  top:0;
  width:24px;
  height:24px;
  cursor:nwse-resize;
  touch-action:none;
  background:linear-gradient(135deg,transparent 45%,#f6eacc90 45% 49%,transparent 49% 56%,#f6eacc90 56% 60%,transparent 60%) 5px 5px/13px 13px no-repeat;
}
.ai-dock button {display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;cursor:pointer;font-size:14px}
.ai-dock button:disabled {cursor:default}
.ai-dock button svg {width:17px;height:17px}
.ai-dock header button {width:40px;border-radius:9px}
.ai-dock header button:hover {background:#ffffff20}
.ai-dock :focus-visible {outline:2px solid var(--gold);outline-offset:2px}
.ai-dock header :focus-visible {outline-color:#ffe2a9;outline-offset:-4px}
.ai-dock .input-wrap textarea:focus-visible {outline:none}
.scope {flex:none;gap:6px;flex-wrap:wrap;padding:3px var(--pad);background:#eff6f1;color:var(--pine);font-size:13px}
.scope button {font-weight:600;text-decoration:underline;text-underline-offset:4px}
.conversation {min-height:0;flex:1;overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;padding:var(--pad)}
.conversation>*+* {margin-top:16px}
.welcome-icon {width:24px;height:24px;color:var(--gold);margin-bottom:10px}
.welcome h2 {font-size:21px;font-weight:700;margin-bottom:6px}
.welcome p {color:var(--dim);margin-bottom:18px;font-size:14px}
.ai-dock .suggestion {
  width:100%;
  justify-content:space-between;
  padding:10px 13px;
  margin:4px 0;
  text-align:left;
  border-radius:9px;
  background:#f8faf7;
  border:1px solid #d7e1d9;
  color:var(--pine);
}
.suggestion:hover {background:#eff6f1;border-color:#96b3a3}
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
.expanded .conversation,.expanded .composer,.expanded .scope {
  padding-inline:max(var(--pad),calc((100% - 720px) / 2));
}
@media(max-width:639px) {
  .ai-launch {width:48px;height:48px}
  .ai-dock header button {width:44px;min-height:44px}
  .titlebar {padding:12px 0 12px 14px;gap:6px}
  .titlebar strong {font-size:16px}
  .input-wrap textarea {font-size:16px}
  .ai-dock .send {min-height:44px}
}
.short .titlebar {padding-block:7px}
.short .composer {padding:6px 10px}
.short .input-wrap {display:flex;align-items:center;gap:6px;padding:4px 6px}
.short .input-wrap textarea {height:32px}
.short .input-wrap small,.short .welcome-icon {display:none}
.short .send {white-space:nowrap}
.short .composer>small {font-size:11px;line-height:1.4;margin-top:3px}
.short .conversation {padding-block:10px}
@media print {
  .ai-launch,.ai-dock {display:none!important}
}
</style>
