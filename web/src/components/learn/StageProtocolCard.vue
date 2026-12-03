<script setup lang="ts">
import Badge from '../Badge.vue'
import CollapsibleSection from '../CollapsibleSection.vue'
import type { StageProtocolInfo } from '../../api'

defineProps<{ sp: StageProtocolInfo }>()
</script>

<template>
  <CollapsibleSection title="当前阶段协议" :hint="sp.label">
    <div class="stage-line">
      <Badge variant="brand" class="mono">{{ sp.stage }}</Badge>
    </div>
    <div class="block-title">推荐动作</div>
    <ul class="actions">
      <li v-for="a in sp.recommended_actions" :key="a">{{ a }}</li>
    </ul>
    <div class="block-title">成功信号</div>
    <ul class="signals">
      <li v-for="s in sp.success_signals" :key="s">{{ s }}</li>
    </ul>
    <div class="block-title">允许偏离的情形</div>
    <ul class="deviations">
      <li v-for="d in sp.allowed_deviations" :key="d">{{ d }}</li>
    </ul>
  </CollapsibleSection>
</template>

<style scoped>
.stage-line { margin-bottom: 8px; }
.block-title { font-size: 11px; font-weight: 600; color: var(--text-3); margin: 8px 0 4px; }
.actions, .signals, .deviations { list-style: none; }
.actions li, .signals li, .deviations li {
  font-size: 12px;
  color: var(--text-2);
  padding: 2px 0 2px 14px;
  position: relative;
  line-height: 1.55;
}
.actions li::before { content: '•'; position: absolute; left: 0; color: var(--brand); }
.signals li::before { content: '✓'; position: absolute; left: 0; color: var(--ok); font-size: 10px; top: 3px; }
.deviations li::before { content: '↷'; position: absolute; left: 0; color: var(--warn); font-size: 10px; top: 3px; }
</style>
