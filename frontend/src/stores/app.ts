import { defineStore } from 'pinia'
import { fetchHealth } from '@/api/review'
import type { HealthStatus } from '@/types'

type HealthState = 'unknown' | 'checking' | 'online' | 'offline'

export const useAppStore = defineStore('app', {
  state: () => ({
    health: null as HealthStatus | null,
    healthState: 'unknown' as HealthState,
    lastError: '' as string,
    // 答疑面板的开合状态放在全局：审查台的内联入口也要能打开它
    assistantOpen: false as boolean,
    // null 表示通用答疑，空字符串表示使用已关联的条款，不附加摘要。
    assistantContext: null as string | null,
  }),

  getters: {
    isDemoMode: (state) => state.health?.demo_mode === true,
    backendOnline: (state) => state.healthState === 'online',
  },

  actions: {
    openAssistant(context: string | null = null) {
      this.assistantContext = context
      this.assistantOpen = true
    },
    closeAssistant() {
      this.assistantOpen = false
    },
    async checkHealth() {
      this.healthState = 'checking'
      try {
        this.health = await fetchHealth()
        this.healthState = 'online'
        this.lastError = ''
      } catch (err) {
        this.healthState = 'offline'
        this.lastError = err instanceof Error ? err.message : '后端不可达'
      }
    },
  },
})
