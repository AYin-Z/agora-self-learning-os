<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ current: string; retryCount: number }>()

const STAGES = [
  { key: 'concept', label: '概念' },
  { key: 'example', label: '例题' },
  { key: 'guided_hint', label: '提示' },
  { key: 'guided_decompose', label: '拆解' },
  { key: 'guided_path', label: '思路' },
  { key: 'summary', label: '总结' },
]

const currentIdx = computed(() => {
  const i = STAGES.findIndex(s => s.key === props.current)
  return i === -1 ? 0 : i
})
</script>

<template>
  <div class="stepper">
    <div v-for="(s, i) in STAGES" :key="s.key" class="seg" :class="{ active: i === currentIdx, done: i < currentIdx }">
      <span class="label">{{ s.label }}</span>
    </div>
    <span v-if="retryCount > 0" class="retry mono">↺ {{ retryCount }}/3</span>
  </div>
</template>

<style scoped>
.stepper { display: flex; align-items: stretch; gap: 3px; padding: 10px 14px; }
.seg {
  flex: 1;
  text-align: center;
  font-size: 10px;
  color: var(--text-3);
  padding: 4px 0;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.02);
  transition: all 0.2s;
}
.seg.done { color: var(--text-2); border-color: rgba(96, 165, 250, 0.25); }
.seg.active {
  color: #fff;
  border-color: transparent;
  background: var(--brand-grad);
  font-weight: 600;
}
.retry {
  display: flex;
  align-items: center;
  font-size: 10px;
  color: var(--warn);
  padding: 0 6px;
  white-space: nowrap;
}
</style>
