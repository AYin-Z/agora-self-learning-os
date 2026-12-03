<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ nodeIndex: number; totalNodes: number; visits: number[] }>()

const nodes = computed(() =>
  Array.from({ length: props.totalNodes }, (_, i) => ({
    i,
    visited: i <= props.nodeIndex,
    current: i === props.nodeIndex,
    visits: props.visits[i] ?? 0,
  })),
)
</script>

<template>
  <div class="rail">
    <div v-for="n in nodes" :key="n.i" class="node" :class="{ current: n.current }">
      <span class="dot" />
      <span v-if="n.visits > 1" class="count mono">×{{ n.visits }}</span>
    </div>
  </div>
</template>

<style scoped>
.rail { display: flex; align-items: center; gap: 6px; }
.node { display: flex; align-items: center; gap: 4px; }
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--border-strong);
  transition: all 0.25s;
}
.node:not(:last-child)::after {
  content: '';
  width: 14px;
  height: 1px;
  background: var(--border);
}
.node.visited .dot { background: rgba(96, 165, 250, 0.45); }
.node.current .dot {
  width: 12px;
  height: 12px;
  background: var(--brand-grad);
  box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.15);
}
.count { font-size: 9px; color: var(--text-3); }
</style>
