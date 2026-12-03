<script setup lang="ts">
withDefaults(defineProps<{ title: string; collapsible?: boolean }>(), { collapsible: false })
</script>

<template>
  <div class="panel">
    <div class="panel-head" :class="{ collapsible }">
      <span class="panel-title">{{ title }}</span>
      <slot name="head" />
    </div>
    <slot />
  </div>
</template>

<style scoped>
.panel {
  background: var(--bg-elev);
  border: var(--hairline);
  border-radius: var(--radius);
  overflow: hidden;
}
.panel-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: var(--hairline);
  background: rgba(255, 255, 255, 0.02);
}
.panel-title { font-size: 12px; font-weight: 600; letter-spacing: 0.3px; color: var(--text-2); }
</style>
