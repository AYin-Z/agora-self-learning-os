<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  bkt?: { overall_mastery: number; mastered: number; total_points: number; points: Record<string, any> }
  roomBktScores?: Record<string, number>
}>()

const THRESHOLD = 0.85

const overall = computed(() => {
  if (props.bkt) return props.bkt.overall_mastery
  const values = Object.values(props.roomBktScores || {})
  if (!values.length) return 0
  return values.reduce((a, b) => a + b, 0) / values.length
})

const mastered = computed(() => {
  if (props.bkt) return props.bkt.mastered
  return Object.values(props.roomBktScores || {}).filter(v => v >= THRESHOLD).length
})

const total = computed(() => {
  if (props.bkt) return props.bkt.total_points
  return Object.keys(props.roomBktScores || {}).length
})

const pct = computed(() => Math.round(Math.min(1, overall.value) * 100))

const points = computed(() => {
  if (props.bkt?.points) {
    return Object.entries(props.bkt.points).map(([k, v]: [string, any]) => ({ name: k, p: v.p_mastered }))
  }
  return Object.entries(props.roomBktScores || {}).map(([k, v]) => ({ name: k, p: v }))
})

// 遗忘风险：掌握度在阈值附近且偏低的知识点
const atRisk = computed(() => points.value.filter(p => p.p >= 0.3 && p.p < THRESHOLD))
</script>

<template>
  <div class="bkt-panel">
    <div class="ring-wrap">
      <svg class="ring" viewBox="0 0 64 64">
        <circle cx="32" cy="32" r="26" class="ring-bg" />
        <circle cx="32" cy="32" r="26" class="ring-fill" :style="{ strokeDashoffset: 163.4 * (1 - overall) }" />
        <line x1="4" y1="32" x2="10" y2="32" class="threshold" />
      </svg>
      <div class="ring-center">
        <span class="pct mono">{{ pct }}%</span>
        <span class="cap">掌握度</span>
      </div>
    </div>
    <div class="stats">
      <span class="stat">{{ mastered }}/{{ total }} 已掌握</span>
      <span class="stat warn" v-if="atRisk.length">⚠ {{ atRisk.length }} 个待巩固</span>
    </div>
    <div v-if="points.length" class="points">
      <div v-for="pt in points" :key="pt.name" class="point-row">
        <span class="pname">{{ pt.name }}</span>
        <span class="pbar"><i :style="{ width: (pt.p * 100) + '%', background: pt.p >= THRESHOLD ? 'var(--ok)' : pt.p >= 0.5 ? 'var(--brand)' : 'var(--warn)' }" /></span>
        <span class="pval mono">{{ pt.p.toFixed(2) }}</span>
      </div>
    </div>
    <div v-else class="empty">还没有练习数据，进入引导阶段后开始追踪</div>
  </div>
</template>

<style scoped>
.bkt-panel { padding: 12px 14px; border-bottom: var(--hairline); }
.ring-wrap { display: flex; align-items: center; gap: 14px; }
.ring { width: 64px; height: 64px; }
.ring-bg { fill: none; stroke: var(--border); stroke-width: 6; }
.ring-fill {
  fill: none;
  stroke: url(#grad);
  stroke: var(--brand);
  stroke-width: 6;
  stroke-linecap: round;
  stroke-dasharray: 163.4;
  transform: rotate(-90deg);
  transform-origin: center;
  transition: stroke-dashoffset 0.5s ease;
}
.threshold { stroke: var(--warn); stroke-width: 2; opacity: 0.7; }
.ring-center { text-align: left; }
.pct { font-size: 22px; font-weight: 700; color: var(--text); letter-spacing: -0.5px; display: block; }
.cap { font-size: 10px; color: var(--text-3); }
.stats { display: flex; gap: 10px; margin-top: 8px; }
.stat { font-size: 11px; color: var(--text-2); }
.stat.warn { color: var(--warn); }
.points { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }
.point-row { display: flex; align-items: center; gap: 8px; }
.pname { width: 56px; font-size: 11px; color: var(--text-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pbar { flex: 1; height: 4px; background: rgba(148, 163, 184, 0.12); border-radius: 2px; overflow: hidden; }
.pbar i { display: block; height: 100%; border-radius: 2px; transition: width 0.4s; }
.pval { width: 34px; text-align: right; font-size: 10px; color: var(--text-3); }
.empty { margin-top: 8px; font-size: 11px; color: var(--text-3); }
</style>
