<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, FileDiff, Printer, ChevronLeft, ChevronRight, ChevronDown, MessageCircle, ListChecks, NotebookPen, Sparkles } from 'lucide-vue-next'
import AssistantDock from '@/components/AssistantDock.vue'
import AgentTrace from '@/components/AgentTrace.vue'
import ClauseViewer from '@/components/ClauseViewer.vue'
import HistoryMenu from '@/components/HistoryMenu.vue'
import ReportSheet from '@/components/ReportSheet.vue'
import { useReviewStore } from '@/stores/review'
import { useAppStore } from '@/stores/app'

import Amounts from '@/components/Amounts.vue'
import PrivacyPreview from '@/components/PrivacyPreview.vue'
import { type MaskPlan, fetchAmounts, type Amount } from '@/api/review'

import { question, useNotes } from '@/stores/notes'
const notes=useNotes()
const store = useReviewStore()
const amounts = ref<Amount[]>([])
const amountError = ref(false)
watch(() => store.document, async d => {
  amounts.value=[]
  amountError.value=false
  if (d?.contract_type!=='lease') return
  try {
    const data=await fetchAmounts(d.id)
    if (d===store.document) amounts.value=data
  } catch { if(d===store.document) amountError.value=true }
})
const props = defineProps<{ docId: string }>()
const app = useAppStore()
const route = useRoute()
const router = useRouter()
const labels = {high:'高风险', medium:'中风险', low:'提示', none:'待复核'}
const types = {lease:'房屋租赁', labor:'劳动合同', prepaid:'预付消费', unknown:'未识别类型'}
const index = ref(0)
const current = computed(() => store.findings[index.value])
const source = computed(() => store.document?.clauses.find(c => c.id === current.value?.clause_id))
const noteId=computed(()=>current.value && store.reviewId && store.phase==='done'
  ? notes.keyFor(props.docId,store.reviewId,current.value) : '')
function move(next:number) {
  if (next < 0 || next >= store.findings.length) return
  index.value = next
  store.select(current.value?.clause_id ?? null)
}
function select(id:string|null) {
  // 同一条款可能有多条批注，点击条款时优先展示与标签等级一致的批注。
  if (!id) return store.select(null)
  const level = store.highlightedClauses[id]
  const n = store.findings.findIndex(f => f.clause_id === id && f.risk_level === level)
  if (n >= 0) move(n)
  else store.select(id)
}
function focusFinding() {
  const target = store.findings.findIndex(f => f.id === route.query.finding || f.clause_id === route.query.clause)
  move(Math.max(0,target))
  if (target < 0 && typeof route.query.clause === 'string') store.select(route.query.clause)
}
watch(() => [props.docId,route.query.review], () => {
  const id=props.docId
  notes.docs=[]
  app.closeAssistant()
  index.value = 0
  void store.resume(id,typeof route.query.review==="string"?route.query.review:undefined)
}, {immediate:true})
watch(() => [store.phase,route.query.finding,route.query.clause], focusFinding)
watch(()=>store.reviewId,id=>{
  notes.docs=[{doc:props.docId,review:id}]
},{flush:'sync'})
watch(current, f => {if (f) store.select(f.clause_id)})
function keys(e:KeyboardEvent) {
  if (app.assistantOpen || document.querySelector('dialog[open]') || e.altKey || e.ctrlKey ||
      (e.target as HTMLElement)?.closest('input,textarea,select,[contenteditable]')) return
  if (e.key==='ArrowRight') move(index.value+1)
  if (e.key==='ArrowLeft') move(index.value-1)
}
const preview=ref<InstanceType<typeof PrivacyPreview>>()
const action=ref<'review'|'ask'>('review')
function approve(masks:MaskPlan) {
  store.masks=masks
  if(action.value==='review') void store.start()
  else ask()
}
function ask(){
  if(!store.masks){action.value='ask';preview.value?.open();return}
  const finding = current.value
  app.openAssistant(finding && !finding.clause_id ? (finding.title+' '+finding.reason).slice(0,400) : '')
}
function start() {
  if (store.phase !== 'ready' && !confirm('重新审查将再次调用模型，继续吗？')) return
  index.value = 0
  action.value='review'
  preview.value?.open()
}
function printReport(){ window.print() }
onMounted(() => window.addEventListener('keydown',keys))
onBeforeUnmount(() => {
  window.removeEventListener('keydown',keys)
  store.abortStream()
  store.reset()
  notes.docs=null
  app.closeAssistant()
})
</script>

<template>
  <div class="fp wide review-view print:hidden">
    <div class="between tools wrap">
      <div class="fp-row trail"><button class="plain" @click="router.push('/')"><ArrowLeft/>首页</button>
        <em>/</em>{{ store.document ? types[store.document.contract_type] : '读取中' }}<em>/</em>审阅手记</div>
      <div class="actions wrap">
        <HistoryMenu/>
        <button v-if="store.phase==='done'" class="plain" @click="printReport"><Printer/>报告</button>
        <button v-if="store.document?.mime_type==='application/pdf'" class="btn pine-fill" @click="router.push('/compare/'+docId)"><FileDiff/>对比修改稿</button>
      </div>
    </div>
    <div v-if="store.error" role="alert" class="issue">
      {{ store.error }} <button class="plain" @click="store.resume(docId)">重新读取</button>
    </div>
    <template v-if="store.document">
      <PrivacyPreview :key="docId" ref="preview" :doc="store.document" @approve="approve"/>
      <div class="review-workspace">
        <ClauseViewer :key="docId" class="reader" :document-id="docId" :document="store.document"
          :labels="labels" :highlights="store.highlightedClauses" :active-clause-id="store.activeClauseId" @select="select"/>
        <AssistantDock :key="'assistant-'+docId" embedded @connect="ask"/>
        <section v-show="!app.assistantOpen" class="analysis-panel" aria-label="风险分析">
          <div class="analysis-toolbar between">
            <div class="analysis-heading">
              <strong><ListChecks aria-hidden="true"/>风险分析</strong>
              <button class="ask-ai" @click="app.openAssistant()"><Sparkles aria-hidden="true"/>AI 小助手</button>
            </div>
            <div v-if="store.findings.length" class="finding-nav">
              <button aria-label="上一条" title="上一条" :disabled="index===0" @click="move(index-1)"><ChevronLeft/></button>
              <label class="finding-picker">
                {{ index+1 }} / {{ store.findings.length }} <ChevronDown aria-hidden="true"/>
                <select aria-label="选择批注" :value="index" @change="move(Number(($event.target as HTMLSelectElement).value))">
                  <option v-for="(f,i) in store.findings" :key="i" :value="i">{{ i+1 }} · {{ f.title }}</option>
                </select>
              </label>
              <button aria-label="下一条" title="下一条" :disabled="index+1>=store.findings.length" @click="move(index+1)"><ChevronRight/></button>
            </div>
          </div>
          <details v-if="amounts.length" class="proof">
            <summary>核对租赁费用 · {{ amounts.length }} 项</summary>
            <Amounts :items="amounts" @locate="store.select"/>
            <button class="plain" @click="ask">向助手询问试算依据</button>
          </details>
          <small v-if="amountError">暂时无法获取试算依据，请核对原文。</small>
          <section class="noteBody" :key="current?.id" aria-live="polite">
            <template v-if="store.phase==='ready'">
              <h2>先核对这份合同</h2>
              <p>{{ store.document.pages.length }} 页 · {{ store.document.clauses.length }} 段 · {{ types[store.document.contract_type] }}</p>
              <blockquote class="question"><strong>审查范围</strong>
                <p>核对合同里的责任、期限和费用，逐条标出需要确认的问题。</p>
              </blockquote>
              <p v-if="store.document.contract_type==='unknown'">目前支持租赁、劳动与预付消费，请换一份合同。</p>
              <template v-else>
                <p>确认后会将相关文本交给外部模型分析。结果仅供阅读参考。</p>
                <button class="btn pine-fill mt-5" @click="start">预览遮盖并开始审查</button>
              </template>
            </template>
            <template v-if="current">
              <div class="noteLabel"><span class="risk-tag" :data-risk="current.risk_level">{{ labels[current.risk_level] }}</span>
                {{ source ? (source.clause_no || '相关段落') + ' · 第 ' + source.page_no + ' 页' : '全文检查 · 未定位到具体条款' }}
                <b v-if="current.needs_review">需复核</b>
              </div>
              <h2>{{ current.title }}</h2>
              <small v-if="source && source.text.trim().replace(/\s+/g, ' ').length>1200">本条仅审查节选，请核对全文。</small>
              <p v-if="current.impact">{{ current.impact }}</p>
              <Amounts v-if="source" :items="amounts" :clause-ids="[source.id]" @locate="store.select"/>
              <details v-if="current.reason.length>85" class="proof">
                <summary>{{ current.reason.slice(0,60) }}… 展开</summary><p>{{ current.reason }}</p>
              </details>
              <p v-else>{{ current.reason }}</p>
              <details class="proof">
                <summary>核对依据 · {{ current.legal_basis.length }} 条引用</summary>
                <p v-if="source">相关段落（请复核定位） · {{ source.text }}</p>
                <p v-for="b in current.legal_basis" :key="b.chunk_id">
                  <RouterLink :to="{name:'laws',query:{article:b.chunk_id}}" target="_blank" rel="noopener"
                    title="在新标签页核对原文">《{{ b.source }}》{{ b.article }} ↗</RouterLink>　{{ b.quote }}
                </p>
                <p v-if="!current.legal_basis.length">暂无可核验的法条摘录，请结合原文自行核对。</p>
                <p v-if="current.suggestion">{{ current.suggestion }}</p>
              </details>
              <blockquote class="question">
                <strong>可以这样问对方</strong>
                <p>{{ question(current) }}</p>
              </blockquote>

            </template>
            <p v-else-if="store.phase==='done'">{{ store.score === null ? '本次结果需另行复核。' : '本次审查范围内暂未发现风险。' }}</p>
            <AgentTrace v-if="store.isStreaming" :steps="store.steps" :progress="store.progress" :elapsed-ms="store.elapsedMs" :streaming="true"/>
          </section>
          <div v-if="current" class="actions sheetActions">
            <button v-if="noteId" class="btn pine-fill" @click="notes.toggle(noteId)"><NotebookPen aria-hidden="true"/>{{ noteId in notes.flags?'已收录 · 移除':'记到沟通笺' }}</button>
            <button class="plain" @click="ask"><MessageCircle/>继续追问</button>
          </div>
        </section>
      </div>
    </template>
    <div v-if="store.phase==='done' || (store.phase==='error' && store.document)" class="between bar wrap">
      <small>{{ store.phase==='error'?'审查中断 · 已返回':'发现' }} {{ store.findings.length }} 项 · 待复核 {{ store.pendingReview }} 项　{{ store.stance }}</small>
      <button class="plain" @click="notes.opened=true">查看沟通笺</button>
      <button class="plain" @click="start">重新审查</button>
    </div>
    <p v-else-if="store.phase==='loading'" role="status">正在读取合同…</p>
  </div>
  <ReportSheet v-if="store.phase==='done'" class="hidden print:block" :document="store.document" :findings="store.findings"
    :score="store.score" :summary="store.summary" :stance="store.stance" :open-question="store.openQuestion"/>
</template>

<style scoped>
.analysis-heading { display:flex; align-items:center; gap:12px }
.analysis-heading strong { white-space:nowrap }
.analysis-toolbar .ask-ai {
  padding:0 11px;
  min-height:36px;
  white-space:nowrap;
  color:#fff1cd;
  background:#ffffff10;
  border:1px solid #f9df9b70;
  border-radius:8px;
  font-size:14px;
  font-weight:600;
}
.analysis-toolbar .ask-ai:hover {background:#ffffff24}
.analysis-toolbar .ask-ai:focus-visible {outline-color:#fff1cd}
@media (max-width:1100px) {
  .analysis-heading {gap:8px}
  .analysis-heading strong svg {display:none}
  .analysis-toolbar {gap:4px;padding-inline:12px;flex-wrap:wrap}
  .analysis-toolbar .ask-ai {padding-inline:8px}
}
@media (max-width:420px) {
  .analysis-toolbar .ask-ai {min-height:42px;font-size:13px}
  .finding-nav button {min-width:34px}
  .analysis-heading strong {font-size:15px}
}
</style>
