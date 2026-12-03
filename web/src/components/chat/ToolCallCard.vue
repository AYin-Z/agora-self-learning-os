<script setup lang="ts">
import { computed } from 'vue'
import Badge from '../Badge.vue'
import type { AgentMessage } from '../../api'

const props = defineProps<{ tc: AgentMessage; mode?: 'simple' | 'expert' }>()

const TOOL_LABEL: Record<string, string> = {
  evaluate_answer: '判分', search_knowledge: '内部检索',
  report_deviation: '偏离声明', summarize_stage: '总结',
  decompose_problem: '问题拆解', record_highlight: '高光记录',
  analyze_emotion: '情绪分析', update_blueprint: '蓝图调整',
}
const toolName = computed(() => TOOL_LABEL[props.tc.tool || ''] || props.tc.tool || '工具')

const correctness = computed(() => {
  const tr = props.tc.tool_result
  if (tr && typeof tr.correctness === 'number') return tr.correctness
  return null
})

const deviationTarget = computed(() => {
  if (props.tc.tool !== 'report_deviation') return null
  try {
    const args = JSON.parse(props.tc.content || '{}')
    return args.target || ''
  } catch { return '' }
})
</script>

<template>
  <div class="tool-card" :class="{ expert: mode === 'expert' }">
    <div class="row">
      <Badge variant="warn">🔧 {{ toolName }}</Badge>
      <Badge v-if="correctness !== null" :variant="correctness >= 0.6 ? 'ok' : 'err'">
        {{ correctness >= 0.6 ? '✅' : '❌' }} {{ Math.round(correctness * 100) }}%
      </Badge>
      <Badge v-if="deviationTarget !== null" variant="brand">
        偏离 → {{ deviationTarget }}
      </Badge>
    </div>
    <div v-if="mode === 'expert' && tc.content" class="args mono">{{ tc.content.slice(0, 200) }}</div>
  </div>
</template>

<style scoped>
.tool-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 7px 12px;
  margin: 2px 0 10px;
  background: rgba(251, 191, 36, 0.05);
  border: 1px solid rgba(251, 191, 36, 0.15);
  border-radius: var(--radius-sm);
}
.row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.args {
  font-size: 11px;
  color: var(--text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
