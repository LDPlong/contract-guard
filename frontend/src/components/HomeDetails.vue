<script setup lang="ts">
import { ref } from 'vue'
import { ArrowRight, ArrowUpRight, PencilLine, Plus, Upload } from 'lucide-vue-next'
import { RouterLink } from 'vue-router'

defineEmits<{ upload: [] }>()

// 摘自 backend/app/services/samples.py 中的 lease 和 revised，首页预览无需上传文件。
const changes = [
  {
    title: '第四条　押金退还',
    original: '乙方提前退租，甲方有权扣留全部押金，押金不予退还。',
    revised: ['退租时凭费用明细扣除应付未付款项，', '余款在交房后7日内退还', '。'],
    note: '退款期限写清楚了。交房当天能拿到扣款明细吗？',
  },
  {
    title: '第五条　提前退租',
    original: '乙方提前退租的，应另向甲方支付两个月租金作为违约金。',
    revised: ['乙方提前30日通知甲方的，', '仍应支付两个月租金', '作为违约金。'],
    note: '即使提前 30 天通知房东，按月租 3,200 元算，违约金还是 6,400 元。',
  },
  {
    title: '第六条　维修责任',
    original: '房屋及设备发生损坏，乙方承担全部维修费用。',
    revised: ['房屋及设备发生损坏，', '自然损耗由甲方维修', '，人为损坏由乙方承担。'],
    note: '比如空调用久了自然老化，按修改稿就由房东维修。入住时可以拍照记下设备的状况。',
  },
  {
    title: '第七条　管理费用',
    original: '',
    revised: ['乙方另付管理费', '每月180元', '。'],
    note: '租满一年要多付 2,160 元。可以问问房东，这笔钱具体包含哪些服务？',
  },
]
const selected = ref(changes[0])

const questions = [
  ['手里只有合同照片，能看吗？', '可以上传清晰的 JPG、PNG 图片或文字版 PDF。单个文件不超过 20 MB，PDF 最多 80 页。扫描版 PDF 请先转成可搜索的 PDF。'],
  ['合同上有身份证号，要先遮住吗？', '建议先遮住身份证号、银行卡号和联系方式。文件会上传到服务器，审查时条款会发给外部模型。上传图片时，图片会直接发给视觉模型。'],
  ['看完以后，怎么删掉合同？', '在页面底部打开「审查记录」，找到对应文件，点删除并确认。这样会一并删除它的审查记录。已经下载到本机的报告需要自己删除。'],
  ['怎么找出合同里改过的地方？', '打开「两稿对照」，依次放入原稿和修改稿，看看哪些条款改了、哪些是新加的。两份文件需要是同类合同的文字版 PDF。'],
]
</script>

<template>
  <section class="revision" aria-labelledby="revision-title">
    <div class="wide details-grid">
      <div>
        <p class="over">两稿对照 · 示例</p>
        <h2 id="revision-title">租房合同改了哪里？</h2>
        <div class="clause-options" role="group" aria-label="选择对照条款">
          <button v-for="item in changes" :key="item.title" :aria-pressed="selected.title === item.title"
            aria-controls="clause-preview" @click="selected = item">
            {{ item.title }} <ArrowRight aria-hidden="true"/>
          </button>
        </div>
      </div>
      <article id="clause-preview" aria-live="polite" aria-atomic="true">
        <h3 class="between">云栖公寓房屋租赁合同 <span>{{ selected.title }}</span></h3>
        <dl>
          <dt>原稿</dt>
          <dd>{{ selected.original || '原稿中没有这一条。' }}</dd>
          <dt>修改稿</dt>
          <dd>{{ selected.revised[0] }}<mark>{{ selected.revised[1] }}</mark>{{ selected.revised[2] }}</dd>
        </dl>
        <p><PencilLine aria-hidden="true"/>{{ selected.note }}</p>
      </article>
      <RouterLink class="compare-link" to="/compare">对照自己的合同 <ArrowUpRight aria-hidden="true"/></RouterLink>
    </div>
  </section>
  <section class="questions" aria-labelledby="questions-title">
    <div class="wide details-grid">
      <div>
        <p class="over">上传前</p>
        <h2 id="questions-title">常见问题</h2>
      </div>
      <div class="answers">
        <details v-for="[question, answer] in questions" :key="question">
          <summary>{{ question }} <Plus aria-hidden="true"/></summary>
          <p>{{ answer }}</p>
        </details>
      </div>
      <div class="actions">
        <button class="btn pine-fill" @click="$emit('upload')"><Upload/>上传合同</button>
        <RouterLink class="plain" to="/guide">使用说明 <ArrowUpRight aria-hidden="true"/></RouterLink>
      </div>
    </div>
  </section>
</template>

<style scoped>
.details-grid {
  display: grid;
  grid-template-columns: 38% 54%;
  gap: 28px 8%;
  align-content: center;
  padding: clamp(52px, 5.6vw, 112px) 1.25%;
  font-size: clamp(16px, 1.12vw, 22px);
}
h2 {
  font-size: clamp(26px, 2.65vw, 56px);
  line-height: 1.4;
  margin-top: .45em;
  font-weight: 600;
}
.revision {
  color: #fffaf0;
  background: linear-gradient(115deg, #10382f, #1b5044);
}
.revision .over, .compare-link { color: #eed19a }
.revision .over::before { background: currentColor }
.clause-options { margin-top: 1.5em }
.clause-options button {
  width: 100%;
  justify-content: space-between;
  border-bottom: 1px solid #ffffff30;
  padding: .75em 0;
  color: #d5e1d9;
}
.clause-options button[aria-pressed=true], .clause-options button:hover {
  color: #ffdf9f;
  border-color: currentColor;
}
.clause-options button[aria-pressed=false]:not(:hover) svg { visibility: hidden }
.compare-link, .actions { justify-self: start; align-self: start }
.compare-link, .actions a { display: inline-flex; align-items: center; gap: .45em }
.compare-link:hover, .actions a:hover { text-decoration: underline; text-underline-offset: 5px }
article, .answers { grid-area: 1 / 2 / 3 / 3 }
article {
  color: var(--ink);
  background: #fffdf6;
  border-radius: 5px;
  box-shadow: 0 16px 44px #09262045;
  padding: 5% 6%;
  font-family: var(--ser);
}
h3 {
  flex-wrap: wrap;
  gap: 4px 12px;
  padding-bottom: 1em;
  border-bottom: 1px solid var(--line);
  font-weight: 600;
}
h3 span, dt { font: 500 .85em/1.6 "Noto Sans SC", "Microsoft YaHei", sans-serif; color: var(--gold) }
dt { margin: 1.3em 0 .3em }
dd { font-size: 1.1em; min-height: 3.5em }
mark { color: #124436; background: #dcebdc; border-bottom: 1px solid #55886a }
article p {
  display: flex;
  gap: .7em;
  text-wrap: pretty;
  border-top: 1px dashed #c6b898;
  margin-top: 1.1em;
  padding-top: 1em;
  color: #765224;
  font-size: .94em;
}
article p svg { margin-top: .25em }
.questions { background: #faf9f4; color: var(--ink) }
.questions .details-grid { grid-template-rows: auto 1fr }
details { border-bottom: 1px solid var(--line) }
details:first-child { border-top: 1px solid var(--line) }
summary {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1em;
  padding: 1.1em 0;
  cursor: pointer;
  font-weight: 500;
}
summary::-webkit-details-marker { display: none }
summary svg, summary:hover { color: var(--gold) }
details[open] svg { transform: rotate(45deg) }
details p { font-size: .9em; padding: 0 2em 1.3em 0; color: var(--dim) }
@media (max-width: 870px) {
  .details-grid { grid-template-columns: 1fr; gap: 20px; padding: 42px 0 }
  article, .answers { grid-area: auto }
  .clause-options { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; font-size: 14px }
  .clause-options button { justify-content: center }
  .clause-options svg { display: none }
  .clause-options button[aria-pressed=true] { background: #ffffff12 }
  article { padding: 20px }
  dd { font-size: 16px }
  .questions .actions { flex-wrap: wrap }
}
</style>
