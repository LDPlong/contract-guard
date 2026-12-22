<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { Menu, PencilLine, X } from 'lucide-vue-next'
import { useRoute, useRouter, RouterLink } from 'vue-router'
import AssistantDock from '@/components/AssistantDock.vue'
import ErrorBoundary from '@/components/ErrorBoundary.vue'
import HistoryMenu from '@/components/HistoryMenu.vue'
import { onGlobalError } from '@/lib/errorBus'
import { useAppStore } from '@/stores/app'

import NoteSheet from '@/components/NoteSheet.vue'
import { useNotes } from '@/stores/notes'
const notes=useNotes()
const app = useAppStore()
const route = useRoute()
const router = useRouter()
const menu = ref<HTMLDialogElement>()
const navigation = ['首页','审阅手记','两稿对照','示例册']
function navigate(i:number) {
  menu.value?.close()
  const current = route.params.docId
  if (i === 1 && current) return router.push('/review/'+current)
  if (i === 2) return router.push('/compare'+(current ? '/'+current : ''))
  return router.push(['/', '/?open=upload', '', '/?open=samples'][i])
}

// 兜底提示：错误边界之外的异常只在控制台留痕，用户需要看到一句话
const globalError = ref('')
let errorTimer: number | undefined

onGlobalError((message) => {
  globalError.value = message
  window.clearTimeout(errorTimer)
  errorTimer = window.setTimeout(() => {
    globalError.value = ''
  }, 8000)
})

onBeforeUnmount(() => window.clearTimeout(errorTimer))

onMounted(() => {
  void app.checkHealth()
})
</script>

<template>
  <div class="fplus-shell flex flex-col" :class="{reading:['review','compare'].includes(String(route.name))}">
    <header class="fp head wide app-chrome">
      <button class="logo" aria-label="ContractGuard 首页" @click="navigate(0)">
        <img src="/contract-guard.svg" alt="" width="48" height="48">ContractGuard
      </button>
      <nav aria-label="主导航">
        <button v-for="(name,i) in navigation" :key="name" :class="{active:route.name===['home','review','compare'][i]}" @click="navigate(i)">{{ name }}</button>
      </nav>
      <button class="my" @click="notes.opened=true"><PencilLine/>沟通笺<span v-if="notes.count" class="counter">{{ notes.count }}</span></button>
      <button class="mobile plain" aria-label="菜单" @click="menu?.showModal()"><Menu/></button>
      <dialog ref="menu" aria-label="导航">
        <div class="between dlgtitle"><h2>目录</h2><button class="close" aria-label="关闭" @click="menu?.close()"><X/></button></div>
        <div class="route-menu"><button v-for="(name,i) in navigation" :key="name" @click="navigate(i)">{{ name }}</button></div>
      </dialog>
    </header>
    <p v-if="app.healthState==='offline'" class="app-chrome text-center text-risk-high" role="alert">服务暂时不可达，请检查连接后刷新。</p>

    <div
      v-if="globalError"
      class="app-chrome fixed left-1/2 top-16 z-50 flex w-[calc(100%-2rem)] max-w-[560px] -translate-x-1/2 items-start gap-3 border border-risk-high/30 bg-white px-3 py-2.5 shadow-lift print:hidden"
      role="alert"
    >
      <p class="flex-1 text-[12px] leading-relaxed text-ink-soft">{{ globalError }}</p>
      <button
        type="button"
        class="shrink-0 text-[11px] text-ink-faint transition-colors hover:text-ink"
        @click="globalError = ''"
      >关闭</button>
    </div>

    <main class="flex-1">
      <ErrorBoundary>
        <RouterView />
      </ErrorBoundary>
    </main>

    <NoteSheet />

    <footer class="app-chrome mt-auto border-t border-line pb-16 sm:pb-0 sm:pr-20">
      <div
        class="mx-auto flex w-full max-w-[1240px] flex-col items-center gap-2 px-4 py-5 text-[11px] leading-relaxed text-ink-faint sm:px-6"
      >
        <p>本工具仅提供风险提示与修改方向，不构成法律意见，不替代执业律师。</p>
        <nav class="flex flex-wrap justify-center items-center gap-4">
          <HistoryMenu/>
          <button v-if="route.name!=='review'" @click="app.openAssistant()">合同答疑</button>
          <RouterLink to="/laws">法规库</RouterLink>
          <RouterLink to="/guide" class="transition-colors hover:text-ink">使用说明</RouterLink>
          <RouterLink to="/terms" class="transition-colors hover:text-ink">使用条款</RouterLink>
          <RouterLink to="/privacy" class="transition-colors hover:text-ink">隐私说明</RouterLink>
          <RouterLink to="/feedback" class="transition-colors hover:text-ink">问题反馈</RouterLink>
        </nav>
      </div>
    </footer>
  </div>
  <AssistantDock />
</template>
