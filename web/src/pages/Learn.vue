<script setup lang="ts">
import { ref, onMounted, nextTick, computed } from 'vue'
import { useRoute } from 'vue-router'
import { startLearn, learnStep, getRoom, type LearnContext, type StepResult, type Room, type BKTSummary } from '../api'

const route = useRoute()
const roomId = route.params.roomId as string

const ctx = ref<any>(null)
const messages = ref<any[]>([])
const userInput = ref('')
const loading = ref(true)
const sending = ref(false)
const chatEl = ref<HTMLElement | null>(null)

// 从 API 获取的蓝图节点信息（用于左侧知识框架）
const blueprintNodes = computed(() => {
  if (!ctx.value?.current_node) return []
  // 简化：使用当前节点展示
  return [ctx.value.current_node]
})

const stateMachine = computed(() => ctx.value?.state_machine)

onMounted(async () => {
  const res = await startLearn(roomId)
  if (res.success) {
    ctx.value = res
    if (res.status === 'completed') {
      messages.value.push({ role: 'system', content: '🎉 恭喜！你已完成本房间所有学习阶段。' })
    }
  } else {
    messages.value.push({ role: 'system', content: '加载失败，请返回重试。' })
  }
  loading.value = false
})

async function send() {
  const msg = userInput.value.trim()
  if (!msg || sending.value) return

  messages.value.push({ role: 'user', content: msg })
  userInput.value = ''
  sending.value = true

  try {
    const res = await learnStep(roomId, msg)
    if (res.success) {
      ctx.value = res
      for (const m of res.messages) {
        messages.value.push(m)
      }
      if (res.room?.status === 'completed' || (res as any).status === 'completed') {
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
  chatEl.value?.scrollTo({ top: chatEl.value.scrollHeight, behavior: 'smooth' })
}

function roleLabel(role: string): string {
  return { architect: '主教', coach: '助教', companion: '学伴', user: '你', system: '系统' }[role] || role
}

function roleClass(role: string): string {
  return role
}
</script>

<template>
  <div class="learn-layout">
    <!-- 左栏：主教 · 知识框架 -->
    <aside class="panel-left">
      <div class="panel-header">📐 知识框架</div>
      <div v-if="ctx" class="panel-body">
        <div class="domain-name">{{ ctx.room.domain }}</div>
        <div class="progress-bar">
          <div class="progress-fill" :style="{ width: ((ctx.current_stage_index + 1) / ctx.total_stages * 100) + '%' }"></div>
        </div>
        <div class="progress-text">阶段 {{ ctx.current_stage_index + 1 }} / {{ ctx.total_stages }}</div>

        <div v-if="ctx.current_node" class="current-node">
          <div class="node-stage">📌 {{ ctx.current_node.stage }}</div>
          <ul v-if="ctx.current_node.objectives?.length" class="node-objectives">
            <li v-for="o in ctx.current_node.objectives" :key="o">{{ o }}</li>
          </ul>
          <div v-if="ctx.current_node.fixed_content" class="node-material">
            📖 {{ ctx.current_node.fixed_content }}
          </div>
        </div>

        <div v-if="stateMachine" class="state-info">
          <div class="state-label">当前教学阶段</div>
          <div class="state-value">{{ stateMachine.description }}</div>
        </div>
      </div>
    </aside>

    <!-- 中栏：对话区 -->
    <main class="panel-center">
      <div class="chat-container" ref="chatEl">
        <div v-if="loading" class="loading">加载中...</div>
        <div v-for="(m, i) in messages" :key="i">
          <div v-if="m.type === 'tool_call'" class="msg-tool">
            <span class="tool-icon">🔧</span>
            <span class="tool-name">{{ m.tool }}</span>
            <span class="tool-result">{{ typeof m.result === 'string' ? m.result : JSON.stringify(m.result).slice(0, 100) }}</span>
          </div>
          <div v-else :class="['msg', roleClass(m.role)]">
            <div class="msg-role">{{ roleLabel(m.role) }}</div>
            <div class="msg-content" v-text="m.content"></div>
          </div>
        </div>
      </div>
      <div class="input-bar">
        <input
          v-model="userInput"
          placeholder="输入你的回答..."
          @keyup.enter="send"
          :disabled="sending || ctx?.room?.status === 'completed'"
        />
        <button @click="send" :disabled="sending || !userInput.trim() || ctx?.room?.status === 'completed'">
          {{ sending ? '...' : '发送' }}
        </button>
      </div>
    </main>

    <!-- 右栏：学伴 · 进度面板 -->
    <aside class="panel-right">
      <div class="panel-header">🧠 学习状态</div>
      <div v-if="ctx" class="panel-body">
        <div class="stat-item">
          <div class="stat-label">当前阶段</div>
          <div class="stat-value">{{ stateMachine?.current === 'concept' ? '概念讲解' : stateMachine?.current === 'example' ? '例题示范' : stateMachine?.current?.includes('guided') ? '你做我评' : '总结' }}</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">重试次数</div>
          <div class="stat-value">{{ stateMachine?.retry_count || 0 }} / 3</div>
        </div>
        <div class="stat-item">
          <div class="stat-label">房间状态</div>
          <div class="stat-value">{{ ctx.room.status === 'active' ? '🟢 学习中' : ctx.room.status === 'completed' ? '✅ 已完成' : ctx.room.status }}</div>
        </div>

        <!-- BKT 掌握度 -->
        <div v-if="ctx.bkt && ctx.bkt.total_points > 0" class="bkt-section">
          <div class="stat-label">知识点掌握</div>
          <div class="bkt-bar-wrap">
            <div class="bkt-bar">
              <div class="bkt-fill" :style="{ width: (ctx.bkt.overall_mastery * 100) + '%' }"></div>
            </div>
            <div class="bkt-pct">{{ Math.round(ctx.bkt.overall_mastery * 100) }}%</div>
          </div>
          <div class="bkt-detail">{{ ctx.bkt.mastered }} / {{ ctx.bkt.total_points }} 已掌握</div>
        </div>

        <router-link to="/" class="back-link">← 返回房间走廊</router-link>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.learn-layout {
  display: grid;
  grid-template-columns: 260px 1fr 220px;
  height: calc(100vh - 57px);
  gap: 0;
}
.panel-left, .panel-right {
  background: rgba(255,255,255,0.02);
  border-right: 1px solid rgba(255,255,255,0.06);
  overflow-y: auto;
}
.panel-right { border-right: none; border-left: 1px solid rgba(255,255,255,0.06); }
.panel-header { padding: 16px; font-size: 14px; font-weight: 600; border-bottom: 1px solid rgba(255,255,255,0.06); }
.panel-body { padding: 16px; }

.domain-name { font-size: 15px; font-weight: 600; margin-bottom: 12px; }
.progress-bar { height: 4px; background: rgba(255,255,255,0.08); border-radius: 2px; margin-bottom: 4px; overflow: hidden; }
.progress-fill { height: 100%; background: linear-gradient(90deg, #60a5fa, #a78bfa); border-radius: 2px; transition: width 0.3s; }
.progress-text { font-size: 12px; color: #64748b; margin-bottom: 16px; }

.current-node { margin-bottom: 16px; }
.node-stage { font-size: 14px; font-weight: 600; color: #a78bfa; margin-bottom: 6px; }
.node-objectives { list-style: none; padding: 0; margin: 0 0 8px; }
.node-objectives li { font-size: 13px; color: #94a3b8; padding: 2px 0; }
.node-objectives li::before { content: '• '; color: #60a5fa; }
.node-material { font-size: 12px; color: #64748b; padding: 8px; background: rgba(255,255,255,0.04); border-radius: 6px; }

.state-info { padding: 12px; background: rgba(96,165,250,0.08); border-radius: 8px; border: 1px solid rgba(96,165,250,0.15); }
.state-label { font-size: 11px; color: #64748b; margin-bottom: 2px; }
.state-value { font-size: 13px; color: #60a5fa; }

/* Chat */
.panel-center { display: flex; flex-direction: column; overflow: hidden; }
.chat-container { flex: 1; overflow-y: auto; padding: 20px; }
.loading { text-align: center; padding: 40px; color: #64748b; }
.msg { margin-bottom: 16px; }
.msg-role { font-size: 11px; font-weight: 600; margin-bottom: 4px; text-transform: uppercase; letter-spacing: 0.5px; }
.msg.architect .msg-role { color: #60a5fa; }
.msg.coach .msg-role { color: #34d399; }
.msg.companion .msg-role { color: #f59e0b; }
.msg.user .msg-role { color: #a78bfa; }
.msg.system .msg-role { color: #64748b; }
.msg-content {
  font-size: 14px; line-height: 1.7; color: #e2e8f0;
  white-space: pre-wrap;
  padding: 12px 16px;
  background: rgba(255,255,255,0.03);
  border-radius: 8px;
  border-left: 3px solid rgba(255,255,255,0.08);
}
.msg.architect .msg-content { border-left-color: #60a5fa; }
.msg.coach .msg-content { border-left-color: #34d399; }
.msg.companion .msg-content { border-left-color: #f59e0b; }
.msg.user .msg-content { border-left-color: #a78bfa; background: rgba(167,139,250,0.08); }

.input-bar { display: flex; gap: 8px; padding: 16px; border-top: 1px solid rgba(255,255,255,0.06); }
.input-bar input {
  flex: 1; padding: 10px 14px; border: 1px solid rgba(255,255,255,0.1); border-radius: 8px;
  background: rgba(255,255,255,0.04); color: #e2e8f0; font-size: 14px; outline: none;
}
.input-bar input:focus { border-color: #a78bfa; }
.input-bar button {
  padding: 10px 20px; border: none; border-radius: 8px;
  background: #a78bfa; color: #fff; font-size: 14px; font-weight: 600;
  cursor: pointer;
}
.input-bar button:disabled { opacity: 0.4; cursor: not-allowed; }

/* Right panel stats */
.stat-item { margin-bottom: 16px; }
.stat-label { font-size: 11px; color: #64748b; margin-bottom: 2px; }
.stat-value { font-size: 14px; font-weight: 500; }
.back-link { display: block; margin-top: 24px; font-size: 13px; color: #64748b; text-decoration: none; }
.back-link:hover { color: #a78bfa; }

/* BKT */
.bkt-section { margin-top: 16px; padding-top: 16px; border-top: 1px solid rgba(255,255,255,0.06); }
.bkt-bar-wrap { display: flex; align-items: center; gap: 8px; margin: 6px 0; }
.bkt-bar { flex: 1; height: 6px; background: rgba(255,255,255,0.08); border-radius: 3px; overflow: hidden; }
.bkt-fill { height: 100%; background: linear-gradient(90deg, #34d399, #60a5fa); border-radius: 3px; transition: width 0.5s; }
.bkt-pct { font-size: 13px; font-weight: 600; color: #34d399; }
.bkt-detail { font-size: 11px; color: #64748b; }

/* Tool calls */
.msg-tool {
  display: flex; align-items: center; gap: 8px; padding: 6px 12px; margin-bottom: 8px;
  background: rgba(251,191,36,0.08); border-radius: 6px; border: 1px solid rgba(251,191,36,0.15);
  font-size: 12px;
}
.tool-icon { font-size: 14px; }
.tool-name { font-weight: 600; color: #f59e0b; }
.tool-result { color: #94a3b8; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

@media (max-width: 900px) {
  .learn-layout { grid-template-columns: 1fr; grid-template-rows: auto 1fr auto; }
  .panel-left, .panel-right { border: none; border-bottom: 1px solid rgba(255,255,255,0.06); max-height: 200px; }
  .panel-right { border-bottom: none; border-top: 1px solid rgba(255,255,255,0.06); }
}
</style>
