<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Loader2, Search } from 'lucide-vue-next'
import {
  fetchArticle,
  fetchArticles,
  fetchSources,
  searchKnowledge,
  type LawArticle,
  type LawSource,
  type SearchHit,
} from '@/api/knowledge'

const PAGE_SIZE = 30

const route = useRoute()
const cited = ref<LawArticle>()
const citationError = ref(false)
watch(() => route.query.article, async (id, _, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  cited.value = undefined
  citationError.value = false
  if (!id) return
  if (typeof id !== 'string' || !/^[a-z_]+:[一二三四五六七八九十百千零〇0-9]+(?:#\d+)?$/.test(id)) {
    citationError.value = true
    return
  }
  try {
    const result = await fetchArticle(id)
    if (active) cited.value = result
  } catch {
    if (active) citationError.value = true
  }
}, { immediate: true })

const sources = ref<LawSource[]>([])
const activeSource = ref<string>('')
const articles = ref<LawArticle[]>([])
const total = ref(0)
const offset = ref(0)
const loading = ref(false)
const keyword = ref('')

const query = ref('')
const searching = ref(false)
const hits = ref<SearchHit[]>([])
const searchedFor = ref('')

const activeMeta = computed(() => sources.value.find((s) => s.source === activeSource.value))
const hasMore = computed(() => articles.value.length < total.value)

const errorMsg = ref('')

async function loadSources() {
  const data = await fetchSources()
  sources.value = data.items
  if (!activeSource.value && data.items.length) {
    activeSource.value = data.items[0].source
  }
}

async function loadArticles(reset = true) {
  if (loading.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    if (reset) {
      offset.value = 0
      articles.value = []
    }
    const page = await fetchArticles({
      source: activeSource.value,
      q: keyword.value.trim() || undefined,
      offset: offset.value,
      limit: PAGE_SIZE,
    })
    total.value = page.total
    articles.value = [...articles.value, ...page.items]
    offset.value = articles.value.length
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : '法规库加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function pickSource(source: string) {
  if (activeSource.value === source) return
  activeSource.value = source
  query.value = ''
  hits.value = []
  await loadArticles(true)
}

async function runSearch() {
  const q = query.value.trim()
  if (!q) {
    clearSearch()
    return
  }
  errorMsg.value = ''
  searching.value = true
  try {
    const data = await searchKnowledge(q, 8)
    hits.value = data.items
    searchedFor.value = q
  } catch (err) {
    hits.value = []
    errorMsg.value = err instanceof Error ? err.message : '检索失败，请稍后重试'
    searchedFor.value = ''
  } finally {
    searching.value = false
  }
}

function clearSearch() {
  query.value = ''
  hits.value = []
  searchedFor.value = ''
}

onMounted(async () => {
  try {
    await loadSources()
    await loadArticles(true)
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : '法规库加载失败，请稍后重试'
  }
})
</script>

<template>
  <div class="wide law-library py-8">
    <header class="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-4">
      <div>
        <h1 class="font-serif text-[clamp(28px,3vw,42px)] leading-tight text-accent">法规库</h1>
        <p class="mt-1.5 text-[15px] text-ink-faint">
          按条浏览或检索。本页展示项目收录的版本，请核对施行日期和适用条件。
        </p>
      </div>

      <div class="law-search flex items-center gap-2">
        <div class="relative min-w-0 flex-1">
          <Search :size="17" class="absolute left-3 top-1/2 -translate-y-1/2 text-ink-faint" />
          <input
            v-model="query"
            type="search"
            placeholder="检索条文，如 押金 返还"
            aria-label="检索条文"
            class="w-full rounded-md border border-line bg-white py-2 pl-10 pr-2 text-ink placeholder:text-ink-faint focus:border-accent"
            @keyup.enter="runSearch"
          />
        </div>
        <button class="btn pine-fill shrink-0 !py-2" :disabled="searching" @click="runSearch">
          <Loader2 v-if="searching" :size="13" class="animate-spin" />
          <span>检索</span>
        </button>
      </div>
    </header>

    <section v-if="route.query.article" class="mt-6 border-l-2 border-accent bg-white p-5" aria-live="polite" aria-label="手记引用原文">
      <p class="label">手记引用原文</p>
      <template v-if="cited">
        <h2 class="mt-2 font-serif text-[19px] text-ink">《{{ cited.source }}》{{ cited.article_no }}</h2>
        <p class="mt-1 text-[12px] text-ink-soft">{{ cited.version }}
          <span v-if="cited.effective_date"> · {{ cited.effective_date }} 施行</span>
          <span v-if="cited.id.includes('#')"> · 引用片段 {{ cited.id.split('#')[1] }}</span>
        </p>
        <p class="mt-4 whitespace-pre-wrap text-[14px] leading-[2] text-ink">{{ cited.content }}</p>
      </template>
      <p v-else-if="citationError" role="alert" class="mt-2 text-risk-high">无法定位这条引用，请按法规名称和条号核对。</p>
      <p v-else class="mt-2 text-ink-soft">正在读取引用原文…</p>
    </section>

    <!-- 加载 / 检索失败：给一句人话，而不是让异常冒到全局提示条 -->
    <div
      v-if="errorMsg"
      class="mt-5 border border-risk-high/30 bg-risk-high/[0.04] px-3 py-2.5"
    >
      <p class="text-[12px] text-ink">{{ errorMsg }}</p>
      <button
        class="mt-1.5 text-[11px] text-accent transition-colors hover:text-ink"
        @click="loadSources().then(() => loadArticles(true))"
      >
        重新加载
      </button>
    </div>

    <!-- 检索结果 -->
    <section v-if="hits.length" class="mt-5">
      <div class="flex items-center justify-between border-b border-line pb-2">
        <p class="label">检索结果 · {{ hits.length }} 条</p>
        <button class="text-[11px] text-ink-faint hover:text-ink" @click="clearSearch">清除</button>
      </div>
      <article v-for="hit in hits" :key="hit.chunk_id" class="border-b border-line py-3.5">
        <div class="flex items-baseline gap-2">
          <span class="font-serif text-[12px] text-ink">{{ hit.article_no }}</span>
          <span class="text-[10px] text-ink-faint">{{ hit.source }}</span>
          <span v-if="hit.effective_date" class="num text-[10px] text-ink-faint">
            施行 {{ hit.effective_date }}
          </span>
        </div>
        <p class="mt-1.5 text-[12.5px] leading-[1.9] text-ink-soft">{{ hit.content }}</p>
      </article>
    </section>

    <!-- 检索无结果 -->
    <section v-else-if="searchedFor" class="mt-6 border border-line bg-white px-4 py-6 text-center">
      <p class="text-[12px] text-ink-soft">没有检索到「{{ searchedFor }}」相关条文</p>
      <p class="mt-1 text-[11px] text-ink-faint">换个说法试试，比如把口语换成法条用词。</p>
      <button class="mt-2 text-accent" @click="clearSearch">返回法规列表</button>
    </section>

    <!-- 浏览 -->
    <div v-else-if="!errorMsg" class="law-browser mt-6 grid gap-8">
      <aside class="lg:border-r lg:border-line lg:pr-6">
        <p class="label">法规</p>
        <ul class="mt-2 space-y-1">
          <li v-for="s in sources" :key="s.source">
            <button
              class="flex w-full items-baseline justify-between gap-2 border-l-2 py-1.5 pl-2.5 text-left transition-colors"
              :class="
                activeSource === s.source
                  ? 'border-accent text-ink'
                  : 'border-transparent text-ink-soft hover:text-ink'
              "
              @click="pickSource(s.source)"
            >
            <span>{{ s.source }}</span>
            <span class="num text-sm text-ink-faint">{{ s.count }}</span>
            </button>
          </li>
        </ul>

        <div v-if="activeMeta" class="mt-4 border-t border-line pt-3 text-sm leading-relaxed text-ink-faint">
          <p>{{ activeMeta.title }}</p>
          <p v-if="activeMeta.version" class="mt-1">{{ activeMeta.version }}</p>
          <p v-if="activeMeta.effective_date" class="num mt-0.5">
            施行 {{ activeMeta.effective_date }}
          </p>
        </div>
      </aside>

      <section>
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-2">
          <p class="label">共 {{ total }} 条</p>
          <input
            v-model="keyword"
            type="search"
            placeholder="在本法规内筛选"
            aria-label="在本法规内筛选"
            class="w-full rounded-md border border-line bg-white px-3 py-1.5 text-[15px] text-ink placeholder:text-ink-faint focus:border-accent sm:w-64"
            @keyup.enter="loadArticles(true)"
          />
        </div>

        <article v-for="a in articles" :key="a.id" class="border-b border-line py-3.5">
          <div class="flex items-baseline gap-2">
            <span class="font-serif text-[12px] text-ink">{{ a.article_no }}</span>
            <span class="text-[10px] text-ink-faint">{{ a.source }}</span>
          </div>
          <p class="mt-1.5 text-[12.5px] leading-[1.9] text-ink-soft">{{ a.content }}</p>
        </article>

        <div class="mt-4 flex items-center justify-center">
          <button
            v-if="hasMore"
            class="btn-ghost text-[12px]"
            :disabled="loading"
            @click="loadArticles(false)"
          >
            <Loader2 v-if="loading" :size="13" class="animate-spin" />
            <span>{{ loading ? '加载中' : '加载更多' }}</span>
          </button>
          <p v-else-if="articles.length" class="text-[11px] text-ink-faint">已到末尾</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.law-library {color:var(--ink);font-size:clamp(15px,1vw,18px)}
.law-search {width:min(100%,clamp(340px,29vw,520px));align-items:stretch}
.law-library .label, .law-library article span:first-child {font-size:1em;color:var(--pine)}
.law-library article span:not(:first-child) {font-size:.82em}
.law-library article p, .law-library section[aria-live] p:not(.label) {
  font-size:1em;
  line-height:1.95;
  max-width:61em;
  text-wrap:pretty;
  overflow-wrap:anywhere;
}
@media(max-width:1023px) {
  .law-search {width:100%}
}
@media(min-width:1024px) {
  .law-browser {
    grid-template-columns:clamp(224px,19%,340px) minmax(0,1fr);
    column-gap:clamp(32px,3vw,64px);
  }
}
</style>
