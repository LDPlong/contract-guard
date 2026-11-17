<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import AssistantDock from '@/components/AssistantDock.vue'
import ErrorBoundary from '@/components/ErrorBoundary.vue'
import HistoryMenu from '@/components/HistoryMenu.vue'
import { onGlobalError } from '@/lib/errorBus'
import { useAppStore } from '@/stores/app'

const app = useAppStore()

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
  <div class="flex min-h-full flex-col">
    <header class="app-chrome sticky top-0 z-20 border-b border-line bg-paper/90 backdrop-blur-sm">
      <!-- 三列 grid：中列 auto 让导航绝对居中，不受左右宽度差挤偏 -->
      <div class="mx-auto grid h-14 w-full max-w-[1240px] grid-cols-[1fr_auto_1fr] items-center px-4 sm:px-6">
        <RouterLink to="/" class="group flex items-center gap-2.5 no-underline justify-self-start">
          <!-- 印章式标识：不用图标库，用一个字更有辨识度 -->
          <span
            class="flex h-7 w-7 items-center justify-center bg-accent font-serif text-[15px] leading-none text-white transition-colors group-hover:bg-accent-deep"
          >契</span>
          <span class="flex items-baseline gap-2">
            <span class="text-[13px] font-medium tracking-[0.04em] text-ink">ContractGuard</span>
            <span class="hidden font-serif text-[12px] text-ink-faint sm:inline">合同风险审查</span>
          </span>
        </RouterLink>

        <nav class="hidden items-center gap-5 text-[12px] sm:flex justify-self-center">
          <RouterLink
            to="/"
            class="text-ink-soft transition-colors hover:text-ink"
            active-class="!text-ink"
          >审查</RouterLink>
          <RouterLink
            to="/laws"
            class="text-ink-soft transition-colors hover:text-ink"
            active-class="!text-ink"
          >法规库</RouterLink>
          <RouterLink
            to="/guide"
            class="text-ink-soft transition-colors hover:text-ink"
            active-class="!text-ink"
          >使用说明</RouterLink>
        </nav>

        <div class="flex items-center gap-3 justify-self-end">
          <span
            v-if="app.isDemoMode"
            class="rounded-card border border-risk-medium/40 px-2 py-0.5 text-[10px] tracking-wide text-risk-medium"
            title="DEMO_MODE=true：当前结果来自本地兜底数据"
          >
            演示模式
          </span>
          <!-- 服务正常是默认态，不值得占一块视觉；只有出问题时才在这里说话 -->
          <HistoryMenu />
          <span
            v-if="app.healthState === 'offline'"
            class="flex items-center gap-1.5 text-[11px] text-risk-high"
            :title="app.lastError"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-risk-high" />
            服务不可达
          </span>
        </div>
      </div>
    </header>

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

    <AssistantDock />

    <footer class="app-chrome mt-auto border-t border-line">
      <div
        class="mx-auto flex w-full max-w-[1240px] flex-col items-center gap-2 px-4 py-5 text-[11px] leading-relaxed text-ink-faint sm:px-6"
      >
        <p>本工具仅提供风险提示与修改方向，不构成法律意见，不替代执业律师。</p>
        <nav class="flex items-center gap-4">
          <RouterLink to="/guide" class="transition-colors hover:text-ink">使用说明</RouterLink>
          <RouterLink to="/terms" class="transition-colors hover:text-ink">使用条款</RouterLink>
          <RouterLink to="/privacy" class="transition-colors hover:text-ink">隐私说明</RouterLink>
          <RouterLink to="/feedback" class="transition-colors hover:text-ink">问题反馈</RouterLink>
        </nav>
      </div>
    </footer>
  </div>
</template>
