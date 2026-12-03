<script setup lang="ts">
import Badge from '../Badge.vue'

defineProps<{
  status: string
  retryCount: number
  maxRetries: number
  domain: string
}>()
</script>

<template>
  <div class="status-bar">
    <Badge :variant="status === 'completed' ? 'ok' : status === 'active' ? 'brand' : 'neutral'">
      {{ status === 'completed' ? '✅ 已完成' : status === 'active' ? '● 学习中' : status }}
    </Badge>
    <span class="domain">{{ domain }}</span>
    <span v-if="retryCount > 0" class="retry mono">↺ {{ retryCount }}/{{ maxRetries }}</span>
  </div>
</template>

<style scoped>
.status-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  flex-wrap: wrap;
}
.domain { font-size: 11px; color: var(--text-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.retry { font-size: 11px; color: var(--warn); }
</style>
