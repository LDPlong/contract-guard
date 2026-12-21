import { defineStore } from 'pinia'
import { computed,ref } from 'vue'
import { getSessionId } from '@/api/http'
import { fetchReview } from '@/api/review'
import { inScope, type Scope, noteKey, readNotes, saveNotes, forgetDocument } from '@/lib/noteKeys'
import type { Finding } from '@/types'

export function question(f:Finding) {
  const tip=f.negotiation_tip?.trim()
  if (tip && /[?？]$/.test(tip)) return tip
  if (f.title.includes('押金')) return '能否列出押金扣费明细，并写清余款何时退还？'
  if (f.title.includes('违约金')) return '违约金在什么情况下收取，如何计算，能否与押金一起扣除？'
  if (f.title.includes('退费')) return '未使用的部分如何退费，多久到账？'
  return tip ? '能否明确以下事项？'+tip : '关于“'+f.title+'”，双方可以怎样约定？'
}

export const useNotes = defineStore('notes',()=>{
  const session=getSessionId()
  let local:Storage|null=null, tab:Storage|null=null
  try {local=window.localStorage;tab=window.sessionStorage} catch { /* memory only */ }
  const pref='cg.keep.'+session
  const remember=ref(false)
  try { remember.value=local?.getItem(pref)==='yes' } catch { local=null }
  const flags=ref(readNotes(remember.value?local:tab,session))
  const warning=ref('')
  const docs=ref<Scope>(null)
  const visible=(key:string)=>inScope(key,session,docs.value)
  const count=computed(()=>Object.keys(flags.value).filter(visible).length)
  const opened=ref(false)

  const keyFor=(doc:string,review:string,f:Finding)=>noteKey(session,doc,review,f.item_id||f.category,f.clause_id||'missing')
  function persist() {
    const ok=saveNotes(remember.value?local:tab,session,flags.value)
    warning.value=ok?'':'无法使用浏览器存储，当前仅保存在内存中。'
  }
  function keep(value:boolean) {
    remember.value=value
    try {
      if (value) local?.setItem(pref,'yes')
      else local?.removeItem(pref)
      ;(value?tab:local)?.removeItem('cg.notes.'+session)
    } catch { remember.value=false }
    persist()
  }
  function toggle(key:string) {
    if (key in flags.value) delete flags.value[key]
    else flags.value[key]=false
    persist()
  }
  function forget(id:string) {
    flags.value=forgetDocument(flags.value,session,id)
    if(docs.value) docs.value=docs.value.filter(d=>d.doc!==id)
    persist()
  }
  async function collect() {
    const ids=new Set<string>()
    for (const key of Object.keys(flags.value)) {
      try {
        const [,,id]=JSON.parse(key)
        if(visible(key) && /^[a-z0-9-]+$/i.test(id)) ids.add(id)
      } catch { /* invalid browser record */ }
    }
    const lines=[]
    for(const id of ids) {
      const result=await fetchReview(id)
      for(const f of result.findings) {
        const key=keyFor(result.document_id,id,f)
        if (!visible(key) || !(key in flags.value)) continue
        lines.push({key,doc:result.document_id,review:id,clause:f.clause_no||'全文',question:question(f),finding:f.id})
      }
    }
    return lines
  }
  return {visible,remember,flags,warning,count,opened,docs,keyFor,persist,keep,toggle,forget,collect}
})
