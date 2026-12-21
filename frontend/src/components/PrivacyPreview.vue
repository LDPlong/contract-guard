<script setup lang="ts">
import {computed,ref} from 'vue'
import {maskPreview,type MaskPlan} from '@/api/review'
import type {DocumentDetail} from '@/types'
const props=defineProps<{doc:DocumentDetail}>()
const emit=defineEmits<{approve:[masks:MaskPlan]}>()
const modal=ref<HTMLDialogElement>()
const data=ref<Awaited<ReturnType<typeof maskPreview>>>()
const selected=ref<number[]>([])
const extra=ref<string[]>([])
const input=ref('')
const error=ref('')
const clauses=computed(()=>new Map(props.doc.clauses.map(c=>[c.id,c.text])))
function token(span:MaskPlan['spans'][number]){
  return Array.from(clauses.value.get(span.id)||'').slice(span.start,span.end).join('')
}
const secrets=computed(()=>[...new Set([...(data.value?.spans||[]).filter((_,i)=>selected.value.includes(i)).map(token),...extra.value])].sort((a,b)=>b.length-a.length))
function preview(text:string) {
  for(const v of secrets.value) if(v) text=text.split(v).join('【已遮盖】')
  return text
}
async function open() {
  error.value=''
  data.value=undefined
  input.value=''
  extra.value=[]
  modal.value?.showModal()
  try {
    data.value=await maskPreview(props.doc.id)
    selected.value=data.value.spans.map((_,i)=>i)
  } catch {error.value='无法读取遮盖建议，请关闭后再试。'}
}
function add() {
  const text=input.value.trim()
  if(!text || !props.doc.clauses.some(c=>c.text.includes(text))) {error.value='请粘贴原文中确实出现的内容。';return}
  if(!extra.value.includes(text)) extra.value.push(text)
  error.value=''
  input.value=''
}
function confirmSelection(){
  if(!data.value || input.value.trim()) return
  emit('approve',{version:data.value.version,spans:data.value.spans.filter((_,i)=>selected.value.includes(i)),extra:[...extra.value],confirmed:true})
  modal.value?.close()
}
defineExpose({open})
</script>
<template>
  <dialog ref="modal" aria-label="敏感信息预览">
    <div class="between dlgtitle"><h2>外发文字预览</h2><button class="plain" @click="modal?.close()">取消</button></div>
    <p>自动建议可能遗漏姓名、地址等内容。可手动补充，同一文字会在全文和本次追问中一并遮盖。原文件仍保存在服务器。</p>
    <p v-if="doc.mime_type!=='application/pdf'" class="issue">图片已发送至视觉服务。以下遮盖仅适用于后续文字审查。</p>
    <p v-if="error" class="issue">{{ error }}</p>
    <template v-if="data">
      <label v-for="(span,i) in data.spans" :key="i" class="block">
        <input type="checkbox" v-model="selected" :value="i"> 遮盖 {{ token(span).slice(0,3) }}••••{{ token(span).slice(-3) }}
      </label>
      <div class="actions"><input class="input-paper" aria-label="手动遮盖文字" v-model="input" maxlength="120" placeholder="粘贴需遮盖的姓名或其他原文" @keydown.enter.prevent="add">
        <button class="btn" @click="add" :disabled="extra.length>=50">添加</button></div>
      <button v-for="(t,i) in extra" class="plain mr-4" :key="t" @click="extra.splice(i,1)">撤销 {{ t.slice(0,1) }}…</button>
      <div class="my-4 max-h-52 overflow-auto border-y py-2 whitespace-pre-wrap break-words">{{ doc.clauses.map(c=>preview(c.text)).join('\n') }}</div>
      <button class="btn pine-fill" @click="confirmSelection" :disabled="!!input.trim()">确认并继续 · 遮盖 {{ secrets.length }} 项</button>
    </template>
    <p v-else-if="!error">正在检查敏感字段…</p>
  </dialog>
</template>
