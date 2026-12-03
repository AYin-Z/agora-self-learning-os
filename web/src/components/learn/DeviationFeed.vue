<script setup lang="ts">
import { ref } from 'vue'
import CollapsibleSection from '../CollapsibleSection.vue'
import Badge from '../Badge.vue'
import type { DeviationInfo } from '../../api'

const props = defineProps<{
  deviations: DeviationInfo[]
  applied?: boolean
  target?: string | null
}>()

const TARGET_LABEL: Record<string, string> = {
  reteach_concept: '回到概念讲解', reteach_example: '回到例题示范',
  advance: '提前推进', stay: '停留在当前阶段',
}
const AGENT_LABEL: Record<string, string> = { architect: '主教', coach: '助教', companion: '学伴' }
const AGENT_COLOR: Record<string, string> = {
  architect: '#60a5fa', coach: '#34d399', companion: '#f59e0b',
}

const open = ref(false)
const hasDeviation = props.deviations.length > 0
const currentTarget = props.applied ? props.target : null
</script>

<template>
  <CollapsibleSection
    title="偏离记录"
    :hint="hasDeviation ? `${deviations.length} 次` : '✓ 遵循方法论流程'"
    :default-open="hasDeviation"
  >
    <div v-if="currentTarget" class="current">
      <Badge variant="brand">本回合已采纳偏离：{{ TARGET_LABEL[currentTarget] || currentTarget }}</Badge>
    </div>
    <div v-if="hasDeviation" class="feed">
      <div v-for="(d, i) in deviations" :key="i" class="dev-row">
        <span class="dot" :style="{ background: AGENT_COLOR[d.agent] || '#64748b' }" />
        <div class="dev-body">
          <div class="dev-head">
            <span class="agent">{{ AGENT_LABEL[d.agent] || d.agent }}</span>
            <span class="target mono">{{ TARGET_LABEL[d.target] || d.target || '—' }}</span>
          </div>
          <div class="reason" :title="d.reason">{{ d.reason }}</div>
        </div>
      </div>
    </div>
    <div v-else class="none">本轮无偏离，模型遵循了 OS 推荐的方法论流程。</div>
    <button v-if="hasDeviation" class="toggle" @click="open = !open">{{ open ? '收起' : '查看详情' }}</button>
  </CollapsibleSection>
</template>

<style scoped>
.current { margin-bottom: 8px; }
.feed { display: flex; flex-direction: column; gap: 8px; }
.dev-row { display: flex; gap: 8px; }
.dot { width: 7px; height: 7px; border-radius: 50%; margin-top: 5px; flex-shrink: 0; }
.dev-head { display: flex; align-items: center; gap: 8px; }
.agent { font-size: 11px; font-weight: 600; color: var(--text-2); }
.target { font-size: 10px; color: var(--brand); }
.reason {
  font-size: 11px;
  color: var(--text-3);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.none { font-size: 11px; color: var(--text-3); }
.toggle { margin-top: 8px; font-size: 11px; color: var(--text-3); background: none; border: none; cursor: pointer; }
.toggle:hover { color: var(--text-2); }
</style>
