<script setup lang="ts">
withDefaults(defineProps<{ agents?: string[] }>(), { agents: () => ['architect'] })

const AGENT_LABEL: Record<string, string> = { architect: '主教', coach: '助教', companion: '学伴' }
const AGENT_COLOR: Record<string, string> = {
  architect: '#60a5fa', coach: '#34d399', companion: '#f59e0b',
}
</script>

<template>
  <div class="thinking">
    <span class="pulse" />
    <span v-for="a in agents" :key="a" class="agent" :style="{ color: AGENT_COLOR[a] }">
      {{ AGENT_LABEL[a] || a }}
    </span>
    <span class="text">思考中…</span>
  </div>
</template>

<style scoped>
.thinking {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  margin: 2px 0 10px;
  font-size: 12px;
  color: var(--text-3);
  background: rgba(255, 255, 255, 0.02);
  border: var(--hairline);
  border-radius: 999px;
}
.pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--brand);
  animation: blink 1.2s ease-in-out infinite;
}
@keyframes blink {
  0%, 100% { opacity: 0.25; }
  50% { opacity: 1; }
}
.agent { font-weight: 600; }
</style>
