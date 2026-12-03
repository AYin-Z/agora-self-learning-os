<script setup lang="ts">
withDefaults(defineProps<{ variant?: 'brand' | 'ok' | 'warn' | 'err' | 'neutral' }>(), {
  variant: 'neutral',
})
</script>

<template>
  <span class="badge" :class="variant"><slot /></span>
</template>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  padding: 3px 7px;
  border-radius: 999px;
  border: 1px solid var(--border);
  color: var(--text-2);
  background: rgba(148, 163, 184, 0.06);
  white-space: nowrap;
}
.brand { color: var(--brand); border-color: rgba(96, 165, 250, 0.35); background: rgba(96, 165, 250, 0.08); }
.ok { color: var(--ok); border-color: rgba(52, 211, 153, 0.35); background: rgba(52, 211, 153, 0.08); }
.warn { color: var(--warn); border-color: rgba(245, 158, 11, 0.35); background: rgba(245, 158, 11, 0.08); }
.err { color: var(--err); border-color: rgba(248, 113, 113, 0.35); background: rgba(248, 113, 113, 0.08); }
</style>
