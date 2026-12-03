<script setup lang="ts">
import Badge from '../Badge.vue'

defineProps<{
  node: any
  stageIndex: number
  totalStages: number
}>()
</script>

<template>
  <div class="node-card">
    <div class="head">
      <span class="stage mono">阶段 {{ stageIndex + 1 }}/{{ totalStages }}</span>
      <Badge v-if="node.interaction_mode && node.interaction_mode !== 'text'" variant="brand">
        {{ node.interaction_mode }}
      </Badge>
    </div>
    <div class="title">{{ node.stage }}</div>
    <ul v-if="node.objectives?.length" class="objectives">
      <li v-for="o in node.objectives" :key="o">{{ o }}</li>
    </ul>
    <div v-if="node.fixed_content" class="material">📖 {{ node.fixed_content }}</div>
  </div>
</template>

<style scoped>
.node-card { padding: 12px 14px; border-bottom: var(--hairline); }
.head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.stage { font-size: 10px; letter-spacing: 1px; color: var(--text-3); }
.title { font-size: 15px; font-weight: 600; color: var(--text); margin-bottom: 6px; }
.objectives { list-style: none; margin: 0 0 8px; }
.objectives li { font-size: 12px; color: var(--text-2); padding: 2px 0; }
.objectives li::before { content: '• '; color: var(--brand); }
.material {
  font-size: 11px;
  color: var(--text-3);
  padding: 7px 9px;
  background: rgba(255, 255, 255, 0.03);
  border-radius: var(--radius-sm);
}
</style>
