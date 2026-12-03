<script setup lang="ts">
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  startLearn, learnStep, getFramework,
  type LearnContext, type FrameworkInfo,
} from '../api'
import NodeProgressRail from '../components/learn/NodeProgressRail.vue'
import NodeInfoCard from '../components/learn/NodeInfoCard.vue'
import StageStepper from '../components/learn/StageStepper.vue'
import BktPanel from '../components/learn/BktPanel.vue'
import MethodologyPanel from '../components/learn/MethodologyPanel.vue'
import MessageBubble from '../components/chat/MessageBubble.vue'
import ToolCallCard from '../components/chat/ToolCallCard.vue'
import ThinkingIndicator from '../components/chat/ThinkingIndicator.vue'
import TurnDivider from '../components/TurnDivider.vue'
import WhiteboardEditor from '../components/whiteboard/WhiteboardEditor.vue'

const route = useRoute()
const roomId = route.params.roomId as string

const ctx = ref<LearnContext | null>(null)
const messages = ref<any[]>([])
const userInput = ref('')
const loading = ref(true)
const sending = ref(false)
const chatEl = ref<HTMLElement | null>(null)

// 输入模式：对话 / 白板
const inputMode = ref<'chat' | 'whiteboard'>('chat')
const isWhiteboardNode = computed(() => ctx.value?.current_node?.interaction_mode === 'whiteboard')
watch(isWhiteboardNode, v => { if (!v) inputMode.value = 'chat' })

// 面板抽屉（窄屏）
const leftOpen = ref(true)
const rightOpen = ref(true)

const framework = computed<FrameworkInfo | null>(() => ctx.value?.framework || null)
const sm = computed(() => ctx.value?.state_machine)

const turns = computed(() => {
  // 回合分组：tool_call 与其后的 speak 属于同一回合
  const groups: any[][] = []
  let cur: any[] = []
  for (const m of messages.value) {
    if (m.type === 'tool_call' && cur.length) { groups.push(cur); cur = [] }
    cur.push(m)
    if (m.type === 'speak' && m.role !== 'user') {
      groups.push(cur); cur = []
    }
  }
  if (cur.length) groups.push(cur)
  return groups
})

async function refreshFramework() {
  try {
    const res = await getFramework(roomId)
    if (res.success && ctx.value) ctx.value.framework = res.framework
  } catch { /* 首载已含 framework，容错 */ }
}

onMounted(async () => {
  const res = await startLearn(roomId)
  if (res.success) {
    ctx.value = res
    if (!res.framework) await refreshFramework()
    if (res.status === 'completed') {
      messages.value.push({ role: 'system', content: '🎉 恭喜！你已完成本房间所有学习阶段。' })
    }
  } else {
    messages.value.push({ role: 'system', content: '加载失败，请返回重试。' })
  }
  loading.value = false
  await nextTick()
  scrollBottom()
})

async function send(text?: string) {
  const msg = (text ?? userInput.value).trim()
  if (!msg || sending.value) return

  messages.value.push({ role: 'user', content: msg })
  userInput.value = ''
  sending.value = true

  try {
    const res = await learnStep(roomId, msg)
    if (res.success) {
      ctx.value = res
      for (const m of res.messages) messages.value.push(m)
      if (res.room?.status === 'completed') {
        messages.value.push({ role: 'system', content: '🎉 恭喜完成所有阶段！' })
      }
    } else {
      messages.value.push({ role: 'system', content: '出错了，请重试。' })
    }
  } catch {
    messages.value.push({ role: 'system', content: '网络错误，请重试。' })
  }

  sending.value = false
  await nextTick()
  scrollBottom()
}

function onWhiteboardSend(text: string) {
  send(text)
}

function scrollBottom() {
  chatEl.value?.scrollTo({ top: chatEl.value.scrollHeight, behavior: 'smooth' })
}
</script>

<template>
  <div class="learn-layout">
    <!-- 左栏：知识框架 · 学习者状态 -->
    <aside class="col-left">
      <div class="col-head">
        <span>📐 知识框架</span>
        <button class="drawer-toggle" @click="leftOpen = !leftOpen">×</button>
      </div>
      <div v-if="ctx" class="left-body">
        <div class="domain-name">{{ ctx.room.domain }}</div>
        <NodeProgressRail
          :node-index="ctx.current_stage_index"
          :total-nodes="ctx.total_stages"
          :visits="ctx.room.node_visits || []"
        />
        <NodeInfoCard
          :node="ctx.current_node"
          :stage-index="ctx.current_stage_index"
          :total-stages="ctx.total_stages"
        />
        <StageStepper :current="sm?.current || 'concept'" :retry-count="sm?.retry_count || 0" />
        <BktPanel :bkt="ctx.bkt" :room-bkt-scores="ctx.room.bkt_scores" />
      </div>
      <div v-else class="left-body loading">加载中…</div>
    </aside>

    <!-- 中栏：对话流 -->
    <main class="col-center">
      <div class="chat-container" ref="chatEl">
        <div v-if="loading" class="loading">加载中...</div>
        <template v-for="(group, gi) in turns" :key="gi">
          <TurnDivider :index="gi" />
          <template v-for="(m, mi) in group" :key="mi">
            <MessageBubble v-if="m.type !== 'tool_call'" :msg="m" show-reasoning />
            <ToolCallCard v-else :tc="m" mode="simple" />
          </template>
        </template>
        <ThinkingIndicator v-if="sending" :agents="['architect', 'coach']" />
      </div>

      <!-- 输入区 -->
      <div class="input-area">
        <div v-if="isWhiteboardNode" class="mode-tabs">
          <button :class="{ active: inputMode === 'chat' }" @click="inputMode = 'chat'">对话</button>
          <button :class="{ active: inputMode === 'whiteboard' }" @click="inputMode = 'whiteboard'">⚗ 仿真白板</button>
        </div>
        <WhiteboardEditor v-if="inputMode === 'whiteboard'" @send="onWhiteboardSend" />
        <div v-else class="input-bar">
          <input
            v-model="userInput"
            placeholder="输入你的回答..."
            @keyup.enter="send()"
            :disabled="sending || ctx?.room?.status === 'completed'"
          />
          <button @click="send()" :disabled="sending || !userInput.trim() || ctx?.room?.status === 'completed'">
            {{ sending ? '…' : '发送' }}
          </button>
        </div>
      </div>
    </main>

    <!-- 右栏：方法论控制台 -->
    <div class="col-right-wrap">
      <button class="right-toggle" @click="rightOpen = !rightOpen" :title="rightOpen ? '收起控制台' : '展开控制台'">
        {{ rightOpen ? '»' : '« 方法论' }}
      </button>
      <MethodologyPanel
        v-if="rightOpen"
        :framework="framework"
        :room-status="ctx?.room?.status || 'active'"
        :room-domain="ctx?.room?.domain || ''"
      />
    </div>
  </div>
</template>

<style scoped>
.learn-layout {
  display: grid;
  grid-template-columns: 280px 1fr 300px;
  height: calc(100vh - 56px);
  overflow: hidden;
}

/* ── 左栏 ── */
.col-left {
  background: var(--bg-elev);
  border-right: var(--hairline);
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
}
.col-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-bottom: var(--hairline);
  font-size: 12px;
  font-weight: 600;
  color: var(--text-2);
}
.drawer-toggle {
  display: none;
  border: none;
  background: none;
  color: var(--text-3);
  font-size: 15px;
  cursor: pointer;
}
.left-body { overflow-y: auto; flex: 1; }
.domain-name { font-size: 14px; font-weight: 600; padding: 12px 14px 6px; }
.loading { padding: 20px; font-size: 12px; color: var(--text-3); }

/* ── 中栏 ── */
.col-center { display: flex; flex-direction: column; min-width: 0; }
.chat-container { flex: 1; overflow-y: auto; padding: 8px 20px 12px; }
.loading { text-align: center; padding: 40px; color: var(--text-3); }

.input-area { border-top: var(--hairline); padding: 10px 16px; background: rgba(255,255,255,0.015); }
.mode-tabs { display: flex; gap: 6px; margin-bottom: 8px; }
.mode-tabs button {
  font-size: 12px;
  padding: 5px 12px;
  border-radius: var(--radius-sm);
  border: var(--hairline);
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
}
.mode-tabs button.active { color: #fff; background: var(--brand-grad); border-color: transparent; font-weight: 600; }
.input-bar { display: flex; gap: 8px; }
.input-bar input {
  flex: 1;
  padding: 10px 14px;
  border: var(--hairline);
  border-radius: var(--radius-sm);
  background: rgba(255,255,255,0.03);
  color: var(--text);
  font-size: 14px;
  outline: none;
  transition: border-color 0.15s;
}
.input-bar input:focus { border-color: var(--brand-2); }
.input-bar button {
  padding: 10px 22px;
  border: none;
  border-radius: var(--radius-sm);
  background: var(--brand-grad);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}
.input-bar button:disabled { opacity: 0.4; cursor: not-allowed; }

/* ── 右栏 ── */
.col-right-wrap { display: flex; min-width: 0; overflow: hidden; }
.right-toggle {
  writing-mode: vertical-rl;
  border: none;
  background: var(--bg-elev);
  color: var(--text-3);
  cursor: pointer;
  font-size: 11px;
  padding: 8px 4px;
  border-left: var(--hairline);
}
.right-toggle:hover { color: var(--text-2); }

/* 窄屏：左栏收起 */
@media (max-width: 1180px) {
  .learn-layout { grid-template-columns: 0 1fr 300px; }
  .col-left { width: 0; opacity: 0; border-right: none; }
}
@media (max-width: 860px) {
  .learn-layout { grid-template-columns: 0 1fr 0; }
  .col-right-wrap .methodology {
    position: fixed;
    right: 0;
    top: 56px;
    bottom: 0;
    width: 300px;
    z-index: 30;
    box-shadow: -8px 0 24px rgba(0,0,0,0.35);
  }
}
</style>
