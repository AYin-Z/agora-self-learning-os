<script setup lang="ts">
import { ref } from 'vue'
import Badge from '../Badge.vue'
import type { AgentMessage } from '../../api'

const props = defineProps<{ msg: AgentMessage; showReasoning?: boolean }>()

const ROLE_LABEL: Record<string, string> = {
  architect: '主教', coach: '助教', companion: '学伴', user: '你', system: '系统',
}
const ROLE_COLOR: Record<string, string> = {
  architect: '#60a5fa', coach: '#34d399', companion: '#f59e0b', user: '#a78bfa', system: '#64748b',
}
const isUser = props.msg.role === 'user'
const reasoningOpen = ref(false)
</script>

<template>
  <div class="bubble" :class="[msg.role, { user: isUser }]">
    <div class="meta">
      <span class="dot" :style="{ background: ROLE_COLOR[msg.role] || '#64748b' }" />
      <span class="role">{{ ROLE_LABEL[msg.role] || msg.role }}</span>
      <Badge v-if="msg.stage" variant="neutral">{{ msg.stage }}</Badge>
    </div>
    <div class="content">{{ msg.content }}</div>
    <div v-if="showReasoning && msg.reasoning" class="reasoning-wrap">
      <button class="reasoning-toggle" @click="reasoningOpen = !reasoningOpen">
        {{ reasoningOpen ? '收起' : '展开' }}思考草稿
      </button>
      <pre v-if="reasoningOpen" class="reasoning">{{ msg.reasoning }}</pre>
    </div>
  </div>
</template>

<style scoped>
.bubble { margin-bottom: 14px; }
.meta { display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }
.dot { width: 7px; height: 7px; border-radius: 50%; }
.role { font-size: 11px; font-weight: 600; color: var(--text-2); letter-spacing: 0.3px; }
.content {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text);
  white-space: pre-wrap;
  padding: 11px 14px;
  background: var(--bg-card);
  border: var(--hairline);
  border-radius: var(--radius);
  border-left: 2px solid rgba(255, 255, 255, 0.08);
}
.architect .content { border-left-color: #60a5fa; }
.coach .content { border-left-color: #34d399; }
.companion .content { border-left-color: #f59e0b; }
.user .content { border-left-color: #a78bfa; background: rgba(167, 139, 250, 0.08); }
.system .content { color: var(--text-3); font-size: 13px; background: none; border: none; padding: 4px 0; }
.reasoning-wrap { margin-top: 6px; }
.reasoning-toggle {
  font-size: 11px;
  color: var(--text-3);
  background: none;
  border: none;
  cursor: pointer;
  padding: 0;
}
.reasoning-toggle:hover { color: var(--text-2); }
.reasoning {
  margin-top: 6px;
  padding: 8px 10px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--text-3);
  background: rgba(100, 116, 139, 0.06);
  border-radius: var(--radius-sm);
  white-space: pre-wrap;
  max-height: 200px;
  overflow-y: auto;
  font-family: var(--mono);
}
</style>
