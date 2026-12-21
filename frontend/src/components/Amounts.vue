<script setup lang="ts">
import { computed } from 'vue'
import type { Amount } from '@/api/review'

const props=defineProps<{items:Amount[];clauseIds?:string[]}>()
const shown=computed(()=>props.items.filter(a=>!props.clauseIds||props.clauseIds.includes(a.clause_id)))
defineEmits<{locate:[id:string]}>()
</script>
<template>
  <div v-if="shown.length" class="moneyLines">
    <div v-for="(a,i) in shown" :key="i">
      <small>{{ a.label }} · {{ a.formula || a.reason }}</small>
      <div class="impact fp-row">
        <b v-if="a.cents!=null">¥{{ (a.cents/100).toLocaleString('zh-CN',{maximumFractionDigits:2}) }}{{ a.unit==='元/月'?'/月':'' }}</b>
        <span v-else>金额待确认</span>
        <button v-for="src in a.sources" :key="src.id" class="plain" @click="$emit('locate',src.id)">{{ src.no || '查看原文' }} ↗</button>
      </div>
    </div>
    <small>按条款条件分别试算，是否同时收取需另行核对。</small>
  </div>
</template>
<style scoped>
.moneyLines{margin:14px 0;border-block:1px solid var(--line);padding:10px 0;line-height:1.6}
.moneyLines .impact{gap:8px;padding:0}
</style>
