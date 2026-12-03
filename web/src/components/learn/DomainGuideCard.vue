<script setup lang="ts">
import CollapsibleSection from '../CollapsibleSection.vue'
import Badge from '../Badge.vue'
import type { DomainGuideInfo } from '../../api'

defineProps<{ dg: DomainGuideInfo }>()

const STRUCTURE_LABEL: Record<string, string> = {
  layered: '层垒式', narrative: '叙事网', spiral: '螺旋式', immersion: '浸泡式',
}
const PROGRESSION_LABEL: Record<string, string> = {
  linear: '线性推进', interleaved: '交错复现', iterative: '迭代重写', networked: '网状跳转',
}
</script>

<template>
  <CollapsibleSection title="领域指南" :hint="`${STRUCTURE_LABEL[dg.knowledge_structure] || dg.knowledge_structure} · ${PROGRESSION_LABEL[dg.progression_model] || dg.progression_model}`">
    <div class="tags">
      <Badge variant="neutral">{{ STRUCTURE_LABEL[dg.knowledge_structure] || dg.knowledge_structure }}</Badge>
      <Badge variant="neutral">{{ PROGRESSION_LABEL[dg.progression_model] || dg.progression_model }}</Badge>
    </div>
    <div class="block-title">教学要点</div>
    <ul class="notes">
      <li v-for="n in dg.teaching_notes" :key="n">{{ n }}</li>
    </ul>
    <div class="block-title">推进策略</div>
    <ul class="notes">
      <li v-for="n in dg.progression_notes" :key="n">{{ n }}</li>
    </ul>
  </CollapsibleSection>
</template>

<style scoped>
.tags { display: flex; gap: 6px; margin-bottom: 6px; }
.block-title { font-size: 11px; font-weight: 600; color: var(--text-3); margin: 8px 0 4px; }
.notes { list-style: none; }
.notes li {
  font-size: 12px;
  color: var(--text-2);
  padding: 2px 0 2px 14px;
  position: relative;
  line-height: 1.55;
}
.notes li::before { content: '›'; position: absolute; left: 0; color: var(--brand-2); }
</style>
