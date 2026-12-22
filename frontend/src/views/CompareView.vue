<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ArrowLeftRight, Upload } from 'lucide-vue-next'
import Amounts from '@/components/Amounts.vue'
import { fetchAmounts, type Amount, fetchDocument, fetchReview, listDocumentReviews, listDocuments } from '@/api/review'
import { prepareFile, sampleFile } from '@/lib/samples'
import { confirmPair, changedRange, type Pair } from '@/lib/compare'
import type { DocumentDetail, DocumentListItem, ReviewDetail } from '@/types'

import { useNotes } from '@/stores/notes'
const notes=useNotes()
const route = useRoute()
const router = useRouter()
const sides = [0,1] as const
const names = ['原稿','修改稿']
const history = ref<DocumentListItem[]>([])
const docs = shallowRef<(DocumentDetail|undefined)[]>([])
const amounts = ref<Amount[][]>([[],[]])
const reports = ref<(ReviewDetail|null)[]>([null,null])
const error = ref('')
const status = ref('')
const rows = ref<Pair[]>([])
const picker=ref<HTMLDialogElement>()
const selections=ref<string[][]>([[],[]])
const undo=ref<Pair[][]>([])
function occupied(i:number,id:string) {
  return rows.value.some(row=>row.state==='手动配对' && idsFor(row,i).includes(id))
}
function applySelection() {
  const [a,b]=sides.map(i=>docs.value[i]!.clauses.map(c=>c.id).filter(id=>selections.value[i].includes(id)))
  const next=confirmPair(rows.value,a,b)
  undo.value.push(rows.value)
  rows.value=next
  picker.value?.close()
}
const showAll = ref(false)
const visible = computed(()=>rows.value.filter(row=>showAll.value || row.state!=='未变'))
let ticket = 0
let worker:Worker|undefined

function choose(i:number,id:string) {
  if (!id) return
  const ids = docs.value.map(d=>d?.id)
  ids[i]=id
  if (!ids[0]) return
  if (ids[0]===ids[1]) { error.value='两稿是同一份文件，请换一份。'; return }
  void router.push('/compare/'+ids.filter(Boolean).join('/'))
}
async function upload(i:number,file?:File) {
  if (!file) return
  if (!file.name.toLowerCase().endsWith('.pdf')) { error.value='两稿对照支持文本 PDF。';return }
  const token = ticket
  status.value='正在解析文件…'
  try {
    const doc=await prepareFile(file)
    if(token===ticket) choose(i,doc.id)
  } catch(e) { if(token===ticket) error.value=String(e) }
  finally { if(token===ticket) status.value='' }
}
async function example() {
  const token=ticket
  status.value='正在解析两份租赁示例…'
  try {
    const a=await prepareFile(await sampleFile(0))
    const b=await prepareFile(await sampleFile(3))
    if(token===ticket) await router.push('/compare/'+a.id+'/'+b.id)
  } catch(e) { if(token===ticket) error.value=String(e) }
  finally { if(token===ticket) status.value='' }
}
async function readReport(doc:DocumentDetail,i:number,token:number) {
  try {
    const recent=(await listDocumentReviews(doc.id)).find(r=>['done','partial'].includes(r.status))
    if (!recent) return
    const detail=await fetchReview(recent.review_id)
    if (token===ticket && detail.document_id===doc.id) {
      reports.value[i]=detail
      notes.docs=docs.value.map((d,j)=>({doc:d!.id,review:reports.value[j]?.id}))
    }
  } catch { if(token===ticket) error.value='审查记录暂时不可用，仍可核对正文。' }
}
async function load() {
  const token=++ticket
  worker?.terminate()
  docs.value=[]
  notes.docs=[]
  rows.value=[]
  undo.value=[]
  picker.value?.close()
  reports.value=[null,null]
  amounts.value=[[],[]]
  status.value='正在读取…'
  error.value=''
  showAll.value=false
  void listDocuments().then(items=>{ if(token===ticket) history.value=items }).catch(()=>{})
  try {
    const ids=[route.params.docId,route.params.otherId].filter(Boolean).map(String)
    const loaded:DocumentDetail[]=[]
    for(const id of ids) {
      const d=await fetchDocument(id)
      if(token!==ticket)return
      if (d.mime_type!=='application/pdf'||d.status!=='parsed'||d.contract_type==='unknown')
        throw Error('请选择已解析的租赁、劳动或预付消费文本 PDF。')
      if (loaded[0]?.id===id || (loaded[0] && loaded[0].contract_type!==d.contract_type))
        throw Error('请选择两份不同文件，且合同类型相同。')
      loaded.push(d)
      docs.value=loaded.slice()
      notes.docs=loaded.map((d,i)=>({doc:d.id,review:reports.value[i]?.id}))
      const side=loaded.length-1
      void readReport(d,side,token)
      if (d.contract_type==='lease') void fetchAmounts(d.id).then(items=>{
        if(token===ticket) amounts.value[side]=items
      }).catch(()=>{ if(token===ticket) error.value='金额暂时不可用，请核对原文。' })
    }
    if (loaded.length===2) {
      status.value='正在核对条款…'
      worker=new Worker(new URL('../lib/compare.worker.ts', import.meta.url),{type:'module'})
      worker.onmessage=({data})=>{ if(token===ticket){ rows.value=data;status.value='' } }
      worker.onerror=()=>{if(token===ticket){ status.value='';error.value='对照中断，请重新选择文件。' }}
      worker.postMessage(loaded.map(d=>d.clauses))
    } else status.value=''
  } catch(e) { if(token===ticket){error.value=String(e);status.value=''} }
}
const lookup = computed(()=>docs.value.map(d=>new Map(d?.clauses.map(c=>[c.id,c]))))
const idsFor=(r:Pair,i:number)=>i===0?r.left:r.right
function paragraph(r:Pair,i:number) {
  return idsFor(r,i).map(id=>lookup.value[i]?.get(id)?.text).join('\n')
}
function risk(row:Pair) {
  if (!reports.value.every(r=>r?.status==='done') || row.state==='待核对') return ''
  const [a,b]=sides.map(i=>new Set(reports.value[i]?.findings.filter(f=>f.clause_id && idsFor(row,i).includes(f.clause_id)).map(f=>f.item_id).filter(Boolean)))
  return [...new Set([...a,...b])].map(k=>k+' '+(a.has(k)?b.has(k)?'仍检出':'此次未检出':'本次检出')).join('　')
}
onMounted(load)
watch(()=>route.path,load)
onBeforeUnmount(()=>{notes.docs=null; ticket++;worker?.terminate()})
</script>
<template>
  <div class="fp wide compare">
    <div class="between tools wrap">
      <div class="fp-row trail"><button class="plain" @click="router.push('/')"><ArrowLeft/>首页</button><em>/</em>两稿对照</div>
      <div class="actions wrap">
        <button class="plain" :disabled="!!status" @click="example">查看租赁双稿示例</button>
        <button v-if="docs[1]" class="plain" @click="router.push('/compare/'+docs[1].id+'/'+docs[0]?.id)"><ArrowLeftRight/>交换两稿</button>
      </div>
    </div>
    <p class="issue" role="alert" v-if="error">{{ error }}</p>
    <div class="folio">
      <div class="spread">
        <section v-for="i in sides" :key="i" class="page" :class="i?'right':'left'">
          <div class="running between">{{ names[i] }}<i>{{ i?'Revised':'Original' }}</i></div>
          <h2 class="paper-title">{{ docs[i]?.filename || '选择'+names[i] }}</h2>
          <select class="input-paper" :aria-label="names[i]+'历史'" :value="docs[i]?.id || ''" :disabled="!!status || (i===1&&!docs[0])" @change="choose(i,($event.target as HTMLSelectElement).value)">
            <option value="">从历史记录中选择</option>
            <option v-for="d in history" :key="d.document_id" :value="d.document_id">{{ d.filename }}</option>
          </select>
          <div class="between wrap">
            <label class="plain cursor-pointer"><Upload class="inline"/> 上传{{ names[i] }}
              <input type="file" class="sr-only" accept=".pdf" :disabled="!!status || (i===1&&!docs[0])" @change="upload(i,($event.target as HTMLInputElement).files?.[0]); ($event.target as HTMLInputElement).value=''">
            </label>
            <RouterLink v-if="docs[i]" class="plain" :to="'/review/'+docs[i]?.id">{{ reports[i]?'查看审阅手记':'去审查此稿' }} ↗</RouterLink>
          </div>
        </section>
      </div>
      <div v-if="rows.length" class="switches between wrap">
        <b>{{ rows.filter(r=>r.state!=='未变').length }} 处变化或待核对</b>
        <button class="plain" @click="selections=[[],[]];picker?.showModal()">手动配对</button>
        <button v-if="undo.length" class="plain" @click="rows=undo.pop()!">撤销上次配对</button>
        <button v-if="undo.length" class="plain" @click="rows=undo[0];undo=[]">恢复自动结果</button>
        <label><input type="checkbox" v-model="showAll"> 显示未变</label>
      </div>
      <div v-for="(row,n) in visible" :key="n" class="spread pair">
        <section v-for="i in sides" :key="i" class="page" :class="i?'right':'left'">
          <div class="between"><small>{{ names[i] }} · {{ row.reason }}</small><b>{{ row.state }}</b></div>
          <p v-if="!idsFor(row,i).length" class="dim">这一侧未找到对应内容</p>
          <RouterLink v-else :to="{path:'/review/'+docs[i]?.id,query:{clause:idsFor(row,i)[0]}}">
            <template v-for="(part,j) in changedRange(paragraph(row,i),paragraph(row,1-i))" :key="j">
              <component v-if="j===1" :is="row.state==='待核对'?'mark':i?'ins':'del'">{{ part }}</component>
              <template v-else>{{ part }}</template>
            </template>
          </RouterLink>
          <Amounts :items="amounts[i]" :clause-ids="idsFor(row,i)" @locate="id=>router.push({path:'/review/'+docs[i]?.id,query:{clause:id}})"/>
          <small v-if="i">{{ risk(row) }}</small>
        </section>
      </div>
    </div>
    <dialog ref="picker" aria-label="手动配对">
      <h2>手动配对</h2>
      <p>分别选择两侧条款，可将拆开的多段合并核对。仅对本次对照有效。</p>
      <section v-for="i in sides" :key="i">
        <b>{{ names[i] }}</b>
        <div class="max-h-44 overflow-y-auto my-2">
          <label v-for="c in docs[i]?.clauses" :key="c.id" class="block cursor-pointer p-2 border-b">
            <input v-model="selections[i]" type="checkbox" :value="c.id" :disabled="occupied(i,c.id)"> {{ c.text }}
          </label>
        </div>
      </section>
      <div class="actions"><button class="btn pine-fill" @click="applySelection" :disabled="!selections.every(s=>s.length)">确认配对</button>
      <button class="plain" @click="picker?.close()">取消</button></div>
    </dialog>
    <div class="bar">
      <b v-if="status" role="status">{{ status }}</b>
      <p v-else-if="rows.length && !visible.length">未发现正文变化。</p>
      <small v-if="!rows.length">请先选择原稿，再上传同类型修改稿。限文本 PDF，文件会上传服务器，请提前遮盖个人信息。</small>
      <small v-else>点击条款返回原文。对照本身不发起模型请求。两稿均审查完成后显示关联项，未再检出不代表风险已解除。</small>
    </div>
  </div>
</template>
<style scoped>
.compare .page{overflow-wrap:anywhere}
.running{color:var(--pine);font-size:16px;font-weight:600}
.paper-title{text-align:left;color:var(--ink);margin-bottom:auto}
.input-paper{border-radius:6px;min-width:0;max-width:100%}
.input-paper:disabled{background:#f6f5f0;color:var(--dim)}
.page label:has(input:disabled){cursor:not-allowed;color:var(--dim)}
.page label:focus-within{outline:2px solid var(--gold);outline-offset:3px}
.compare .page .between.wrap{padding-top:12px}
.switches{background:#eeeadd;padding:12px 5%;color:var(--pine)}
.pair .page{border-top:1px solid var(--line);font:17px/1.95 var(--ser);white-space:pre-wrap}
.pair b,.pair small{font:14px/1.8 system-ui;color:var(--gold)}
.pair ins{color:#155242;background:#dfede3}
.pair del{color:#963c27;background:#fae3dc}
.pair mark{background:#faeac2}
.bar{margin:24px 0}
</style>
