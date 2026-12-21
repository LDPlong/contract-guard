<script setup lang="ts">
import { ArrowUpRight } from 'lucide-vue-next'
import { examples } from '@/lib/samples'
defineProps<{all?: boolean}>()
defineEmits<{ select: [index: number] }>()
</script>
<template>
  <div class="examples">
    <button v-for="([key, name, caption], i) in examples.slice(0, all ? 4 : 3)" :key="key" @click="$emit('select',i)">
      <span class="idx">0{{ i+1 }}</span><span><strong>{{ name }}</strong><small>{{ caption }}</small></span>
      <ArrowUpRight/>
    </button>
  </div>
</template>
