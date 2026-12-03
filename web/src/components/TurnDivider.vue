<script setup lang="ts">
defineProps<{ index: number }>()
</script>

<template>
  <div class="turn-divider">
    <span class="line" />
    <span class="label mono">TURN {{ String(index + 1).padStart(2, '0') }}</span>
    <span class="line" />
  </div>
</template>

<style scoped>
.turn-divider {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 18px 0 6px;
  user-select: none;
}
.line { flex: 1; height: 1px; background: var(--border); }
.label { font-size: 10px; letter-spacing: 1.5px; color: var(--text-3); }
</style>
