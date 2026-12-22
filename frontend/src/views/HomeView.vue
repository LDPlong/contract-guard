<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ArrowUpRight, CircleAlert, LockKeyhole, Upload, X } from 'lucide-vue-next'
import { listDocuments } from '@/api/review'
import { sampleFile, prepareFile } from '@/lib/samples'
import SampleBook from '@/components/SampleBook.vue'
import HomeDetails from '@/components/HomeDetails.vue'
import type { DocumentListItem } from '@/types'

const router = useRouter()
const route = useRoute()
const dialog = ref<HTMLDialogElement>()
const input = ref<HTMLInputElement>()
const file = ref<File>()
const mode = ref<'upload' | 'sample'>('upload')
const busy = ref(false)
const dragging = ref(false)
const error = ref('')
const last = ref<DocumentListItem>()

function open(kind: 'upload' | 'sample') {
  if (busy.value) return
  mode.value = kind
  error.value = ''
  file.value = undefined
  dialog.value?.showModal()
}
function pick(f?: File) {
  dragging.value = false
  if (busy.value || !f) return
  error.value = ''
  file.value = f
}
async function submit(index?: number) {
  if (busy.value) return
  error.value = ''
  busy.value = true
  try {
    const selected = index === undefined ? file.value : await sampleFile(index)
    if (!selected) return
    const doc = await prepareFile(selected)
    if (dialog.value?.open) await router.push({name:'review',params:{docId:doc.id}})
  } catch (e) {
    error.value = e instanceof Error ? e.message : '上传失败，请重试。'
  } finally {
    busy.value = false
  }
}
function sample(index:number) {
  open('sample')
  void submit(index)
}
function sync() {
  if (route.query.open === 'samples') open('sample')
  if (route.query.open === 'upload') open('upload')
}
onMounted(async () => {
  sync()
  try { last.value = (await listDocuments()).find(d => ['parsed','done','partial'].includes(d.status)) }
  catch { /* 首页仍可选择文件 */ }
})
watch(() => route.query.open, sync)
</script>
<template>
  <div class="fp appear">
    <div class="wide hero">
      <div class="intro">
        <div class="over">合同风险审查</div>
        <h1>这份合同，<b>我该注意什么？</b></h1>
        <p>提前退租要赔多少？加班费算在工资里吗？<br>上传合同，对着原文看风险提示。</p>
        <div class="actions">
          <button class="btn pine-fill" @click="open('upload')"><Upload/>上传合同</button>
          <button class="plain" @click="sample(0)">查看审查示例 <ArrowUpRight/></button>
        </div>
        <small class="fp-row"><LockKeyhole/>仅当前会话可见，可随时删除</small>
        <button v-if="last" class="resume" @click="router.push('/review/'+last.document_id)">
          接着读 <span>{{ last.filename }}</span> <ArrowUpRight/>
        </button>
      </div>
      <button class="desk" @click="sample(0)" aria-label="查看押金退还示例">
        <span class="cover">
        </span>
        <span class="sheets">
        <span class="contract">
        <span class="docline">
        <em>LEASE AGREEMENT</em>示例文本</span>
        <span class="doctitle">房屋租赁合同</span>
        <strong>第三条　租金及支付方式</strong>
        <span class="para">月租金人民币 3,200 元，按季度支付。租赁押金为一个月租金，签约时支付。</span>
        <strong>第四条　押金退还</strong>
        <span class="para">乙方提前退租，甲方有权扣留全部押金，</span>
        <mark>押金不予退还。</mark>
        <span class="sign between">出租方签字<span>承租方签字</span>
        </span>
        <span class="clip">
        </span>
        </span>
        </span>
        <span class="pen">
        <i>
        </i>
        </span>
        <span class="annotation">
        <span class="tiny fp-row">
        <b>
        <CircleAlert/> 高风险</b>第四条 · 押金退还</span>
        <span class="caption">提前退租，押金可能全被扣</span>
        <span class="fp-row">
        <em class="money">¥3,200</em>
        <span>涉及金额</span>
        <ArrowUpRight/>
        </span>
        </span>
        </button>
    </div>
    <div class="catalog"><div class="wide"><SampleBook @select="sample"/></div></div>
    <HomeDetails @upload="open('upload')"/>
    <dialog ref="dialog" aria-labelledby="picker-title" @close="route.query.open && router.replace('/')">
      <div class="dlgtitle between">
        <h2 id="picker-title">{{ mode === 'sample' ? '示例册' : '上传合同' }}</h2>
        <button class="close" aria-label="关闭" @click="dialog?.close()"><X/></button>
      </div>
      <p v-if="busy" role="status">正在读取文件并提取条款…</p>
      <template v-else-if="mode === 'sample'">
        <p>以下为合成示例，选择后将解析真实 PDF。租赁示例附修改稿，可在两稿对照中打开。</p>
        <SampleBook all @select="submit"/>
      </template>
      <template v-else>
        <p>支持租赁、劳动与预付消费合同。PDF 不超过 80 页，单个文件不超过 20 MB。</p>
        <input ref="input" type="file" hidden accept=".pdf,.jpg,.png,.jpeg" @change="pick(input?.files?.[0])">
        <button class="dropZone" :class="{dragging}" @click="input?.click()" @dragover.prevent="dragging=true"
          @dragleave="dragging=false" @drop.prevent="pick($event.dataTransfer?.files[0])">
          <Upload/>{{ file?.name || '点选或拖入 PDF、JPG、PNG' }}
        </button>
        <small>文件将上传至服务器，审查会调用外部模型。图片会直接发送给视觉模型，请在上传前自行遮盖身份、银行及联系方式等敏感信息。</small>
        <div class="actions dlgactions">
          <button class="btn pine-fill" :disabled="!file" @click="submit()">上传并预览</button>
          <button class="plain" @click="open('sample')">先看示例</button>
        </div>
      </template>
      <p v-if="error" role="alert" class="issue">{{ error }}</p>
    </dialog>
  </div>
</template>
