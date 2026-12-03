<script setup lang="ts">
import { ref, watch } from 'vue'
import StageProtocolCard from './StageProtocolCard.vue'
import DomainGuideCard from './DomainGuideCard.vue'
import DeviationFeed from './DeviationFeed.vue'
import RoomStatusBar from './RoomStatusBar.vue'
import type { FrameworkInfo } from '../../api'

const props = defineProps<{
  framework: FrameworkInfo | null
  roomStatus: string
  roomDomain: string
}>()

const viewMode = ref<'full' | 'simple'>('full')
const saved = localStorage.getItem('agora.framework.view')
if (saved === 'simple') viewMode.value = 'simple'

watch(viewMode, v => localStorage.setItem('agora.framework.view', v))
</script>

<template>
  <aside class="methodology">
    <div class="ctrl-head">
      <span class="title">方法论控制台</span>
      <button class="view-toggle" @click="viewMode = viewMode === 'full' ? 'simple' : 'full'">
        {{ viewMode === 'full' ? '简洁' : '完整' }}
      </button>
    </div>

    <template v-if="framework">
      <template v-if="viewMode === 'full'">
        <StageProtocolCard :sp="framework.stage_protocol" />
        <DomainGuideCard :dg="framework.domain_guide" />
      </template>
      <DeviationFeed
        :deviations="framework.deviations || framework.deviation_history || []"
        :applied="framework.deviation_applied"
        :target="framework.deviation_target"
      />
    </template>
    <div v-else class="loading">框架加载中…</div>

    <RoomStatusBar
      :status="roomStatus"
      :retry-count="framework?.learner.retry_count ?? 0"
      :max-retries="framework?.learner.max_retries ?? 3"
      :domain="roomDomain"
    />
  </aside>
</template>

<style scoped>
.methodology {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg-elev);
  border-left: var(--hairline);
}
.ctrl-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-bottom: var(--hairline);
}
.title { font-size: 12px; font-weight: 600; letter-spacing: 0.3px; color: var(--text-2); }
.view-toggle {
  font-size: 11px;
  color: var(--text-3);
  background: none;
  border: var(--hairline);
  border-radius: var(--radius-sm);
  padding: 3px 8px;
  cursor: pointer;
  transition: all 0.15s;
}
.view-toggle:hover { color: var(--text); border-color: var(--border-strong); }
.loading { padding: 20px; font-size: 12px; color: var(--text-3); }
</style>
