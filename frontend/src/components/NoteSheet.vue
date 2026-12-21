<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { X } from 'lucide-vue-next'
import { useNotes } from '@/stores/notes'

const notes=useNotes()
const router=useRouter()
const sheet=ref<HTMLDialogElement>()
const lines=ref<Awaited<ReturnType<typeof notes.collect>>>([])
const error=ref('')
const loading=ref(false)
const preview=ref(false)
let request=0
watch([()=>notes.opened,()=>notes.docs],async ([open])=>{
  const token=++request
  if(!open){sheet.value?.close();return}
  preview.value=false
  if (!sheet.value?.open) sheet.value?.showModal()
  lines.value=[]
  error.value=''
  loading.value=true
  try {
    const data=await notes.collect()
    if(token===request) lines.value=data
  } catch {if(token===request) error.value='无法读取部分历史记录，请重新打开或清理失效记录。'}
  finally {if(token===request)loading.value=false}
})
const shown=computed(()=>lines.value.filter(l=>l.key in notes.flags && notes.visible(l.key)))
function alias(id:string) {
  if(notes.docs?.length===2) return notes.docs[0].doc===id?'原稿':'修改稿'
  return '合同 '+(Array.from(new Set(shown.value.map(l=>l.doc))).indexOf(id)+1)
}
const output=computed(()=>['合同沟通笺　'+new Date().toLocaleString(), ...shown.value.map(l=>
  (notes.flags[l.key]?'☑':'☐')+' '+alias(l.doc)+' · 版本 '+l.review.slice(0,6)+' · '+l.clause+'　'+l.question)].join('\n\n'))
function download() {
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob(['\uFEFF'+output.value],{type:'text/plain;charset=utf-8'}))
  link.download='合同沟通笺.txt'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
function removeAll() {
  if(confirm('清空此浏览器当前会话的所有沟通记录？')) {notes.flags={}; notes.persist()}
}
function print(){ window.print() }
</script>
<template>
  <dialog ref="sheet" class="fp noteSheet" aria-label="沟通笺" @close="notes.opened=false">
    <div class="dlgtitle between"><h2>沟通笺</h2><button class="close" aria-label="关闭" @click="notes.opened=false"><X/></button></div>
    <small>已沟通 {{ shown.filter(l=>notes.flags[l.key]).length }} / {{ shown.length }}　勾选仅记录沟通进度，风险仍需复核。</small>
    <p v-if="loading">正在读取问题…</p>
    <p v-else-if="error" class="issue">{{ error }}</p>
    <p v-else-if="!shown.length">暂未收录问题。从审阅手记中选择一条批注，审查完成后即可记下。</p>
    <pre v-else-if="preview" class="whitespace-pre-wrap py-4">{{ output }}</pre>
    <template v-else>
      <div class="lineitem" v-for="l in shown" :key="l.key">
        <input type="checkbox" :id="l.finding" v-model="notes.flags[l.key]" @change="notes.persist">
        <div><label :for="l.finding">{{ l.question }}</label>
          <button class="plain" @click="notes.opened=false;router.push({path:'/review/'+l.doc,query:{finding:l.finding,review:l.review}})">{{ alias(l.doc) }} · {{ l.clause }} ↗</button>
        </div>
        <button aria-label="移除" @click="notes.toggle(l.key)"><X/></button>
      </div>
    </template>
    <div class="between wrap">
      <label><input type="checkbox" :checked="notes.remember" @change="notes.keep(!notes.remember)"> 在本机记住</label>
      <button class="plain" v-if="notes.count && notes.docs===null" @click="removeAll">清空全部</button>
    </div>
    <small>{{ notes.warning || '仅保存条目标识和勾选状态。导出前请核对是否包含敏感信息。' }}</small>
    <div class="actions dlgactions">
      <button class="btn" @click="notes.opened=false">返回阅读</button>
      <button v-if="shown.length" class="btn" @click="preview=!preview">{{ preview?'返回编辑':'预览导出' }}</button>
      <template v-if="shown.length&&preview">
        <button class="btn pine-fill" @click="download">保存 TXT</button>
        <button class="plain" @click="print">打印</button>
      </template>
    </div>
  </dialog>
</template>
<style>
@media print{
  #app:has(.noteSheet[open]) .fplus-shell > :not(.noteSheet), .noteSheet > :not(pre){display:none!important}
  .noteSheet[open]{position:static;width:100%;max-height:none;overflow:visible;padding:0;border:none;box-shadow:none}
  .noteSheet::backdrop{background:white}
}
</style>
