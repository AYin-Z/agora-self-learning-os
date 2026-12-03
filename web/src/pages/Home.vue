<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { listTemplates, listRooms, createRoom, type Template, type RoomSummary } from '../api'
import Badge from '../components/Badge.vue'

const router = useRouter()
const templates = ref<Template[]>([])
const rooms = ref<RoomSummary[]>([])
const loading = ref(true)
const creating = ref('')

const TEMPLATE_META: Record<string, { icon: string; color: string }> = {
  python: { icon: '🐍', color: '#38bdf8' },
  calculus: { icon: '∫', color: '#a78bfa' },
  english: { icon: '🗣', color: '#34d399' },
  physics: { icon: '⚛', color: '#f59e0b' },
  writing: { icon: '✍', color: '#f472b6' },
}

const MODE_LABEL: Record<string, string> = {
  text: '对话', code_sandbox: '代码沙盒', whiteboard: '仿真白板',
  video_comment: '视频讲解', voice: '语音室',
}
const STRUCTURE_LABEL: Record<string, string> = {
  layered: '层垒', narrative: '叙事', spiral: '螺旋', immersion: '浸泡',
}
const PROGRESSION_LABEL: Record<string, string> = {
  linear: '线性', interleaved: '交错', iterative: '迭代', networked: '网状',
}

onMounted(async () => {
  const [tRes, rRes] = await Promise.all([listTemplates(), listRooms()])
  if (tRes.success) templates.value = tRes.templates
  if (rRes.success) rooms.value = rRes.rooms
  loading.value = false
})

async function doCreate(templateId: string) {
  creating.value = templateId
  const res = await createRoom(templateId)
  if (res.success && res.room) {
    router.push(`/learn/${res.room.id}`)
  } else {
    alert(res.error || '创建失败')
  }
  creating.value = ''
}

function nodeModes(t: Template): string[] {
  const modes = new Set<string>()
  for (const n of t.pedagogy_flow || []) if (n.interaction_mode) modes.add(n.interaction_mode)
  return [...modes]
}
</script>

<template>
  <div class="home">
    <!-- 英雄区 -->
    <div class="hero">
      <h1>想学什么？</h1>
      <p class="hero-desc">选择一个领域，Agora 为你构建专属学习空间 — 模型负责教，OS 负责让教学有效</p>
    </div>

    <!-- 已有房间 -->
    <section v-if="rooms.length > 0" class="section">
      <div class="section-head">
        <h2>你的房间</h2>
        <span class="section-hint">{{ rooms.length }} 个学习空间</span>
      </div>
      <div class="room-grid">
        <div
          v-for="r in rooms"
          :key="r.id"
          class="room-card"
          @click="router.push(`/learn/${r.id}`)"
        >
          <div class="room-top">
            <span class="room-icon" :style="{ color: TEMPLATE_META[r.id.split('_')[0]]?.color || 'var(--text-2)' }">
              {{ TEMPLATE_META[r.id.split('_')[0]]?.icon || '📚' }}
            </span>
            <Badge :variant="r.status === 'completed' ? 'ok' : r.status === 'active' ? 'brand' : 'neutral'">
              {{ r.status === 'active' ? '学习中' : r.status === 'completed' ? '已完成' : r.status }}
            </Badge>
          </div>
          <div class="room-domain">{{ r.domain }}</div>
          <div class="room-node muted">{{ r._meta?.current_node_name || '—' }}</div>
          <div class="progress">
            <div class="progress-fill" :style="{ width: (r._meta?.progress_pct ?? 0) + '%' }" />
          </div>
          <div class="room-foot">
            <span class="muted mono">{{ r._meta?.progress_pct ?? 0 }}%</span>
            <span class="muted" v-if="r._meta?.bkt_overview?.total">
              掌握 {{ Math.round((r._meta.bkt_overview.overall) * 100) }}%
            </span>
            <span class="muted" v-else>尚未开始练习</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 模板列表 -->
    <section class="section">
      <div class="section-head">
        <h2>选择领域模板</h2>
        <span class="section-hint">官方手写蓝图 · AI 填充血肉</span>
      </div>
      <div v-if="loading" class="empty">加载中...</div>
      <div v-else class="template-grid">
        <div v-for="t in templates" :key="t._id" class="template-card" @click="doCreate(t._id)">
          <div class="t-icon" :style="{ color: TEMPLATE_META[t._id]?.color || 'var(--text-2)' }">
            {{ TEMPLATE_META[t._id]?.icon || '📚' }}
          </div>
          <div class="t-info">
            <div class="t-name">{{ t.domain }}</div>
            <div class="t-desc">{{ t.description || `${t.pedagogy_flow?.length || 0} 个学习阶段` }}</div>
            <div class="t-tags">
              <Badge v-for="m in nodeModes(t)" :key="m" variant="brand">{{ MODE_LABEL[m] || m }}</Badge>
              <Badge variant="neutral">{{ STRUCTURE_LABEL[t.knowledge_structure] || t.knowledge_structure }}</Badge>
              <Badge variant="neutral">{{ PROGRESSION_LABEL[t.progression_model] || t.progression_model }}</Badge>
            </div>
          </div>
          <button class="t-btn" :disabled="creating === t._id">
            {{ creating === t._id ? '创建中…' : '开始学习' }}
          </button>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.home { padding: 24px 32px 48px; }
.hero { text-align: center; padding: 48px 20px 32px; }
.hero h1 {
  font-size: 34px;
  font-weight: 700;
  margin: 0 0 10px;
  background: var(--brand-grad);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}
.hero-desc { font-size: 14px; color: var(--text-3); margin: 0; }

.section { margin-top: 28px; }
.section-head { display: flex; align-items: baseline; gap: 10px; margin-bottom: 14px; }
.section-head h2 { font-size: 16px; font-weight: 600; }
.section-hint { font-size: 12px; color: var(--text-3); }
.empty { text-align: center; padding: 40px; color: var(--text-3); }

.room-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; }
.room-card {
  background: var(--bg-card);
  border: var(--hairline);
  border-radius: var(--radius);
  padding: 16px;
  cursor: pointer;
  transition: border-color 0.2s, transform 0.2s;
}
.room-card:hover { border-color: rgba(96, 165, 250, 0.4); transform: translateY(-1px); }
.room-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.room-icon { font-size: 22px; }
.room-domain { font-size: 15px; font-weight: 600; margin-bottom: 2px; }
.room-node { font-size: 12px; margin-bottom: 10px; }
.progress { height: 4px; background: rgba(148, 163, 184, 0.12); border-radius: 2px; overflow: hidden; margin-bottom: 8px; }
.progress-fill { height: 100%; background: var(--brand-grad); border-radius: 2px; transition: width 0.4s; }
.room-foot { display: flex; justify-content: space-between; font-size: 11px; }

.template-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 12px; }
.template-card {
  display: flex;
  align-items: center;
  gap: 14px;
  background: var(--bg-card);
  border: var(--hairline);
  border-radius: var(--radius);
  padding: 18px;
  cursor: pointer;
  transition: border-color 0.2s, transform 0.2s;
}
.template-card:hover { border-color: rgba(167, 139, 250, 0.4); transform: translateY(-1px); }
.t-icon { font-size: 30px; font-family: var(--mono); }
.t-info { flex: 1; min-width: 0; }
.t-name { font-size: 15px; font-weight: 600; }
.t-desc { font-size: 12px; color: var(--text-3); margin-top: 2px; }
.t-tags { display: flex; gap: 5px; margin-top: 8px; flex-wrap: wrap; }
.t-btn {
  padding: 7px 14px;
  border: 1px solid rgba(167, 139, 250, 0.4);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--brand-2);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.2s;
  white-space: nowrap;
}
.t-btn:hover:not(:disabled) { background: rgba(167, 139, 250, 0.1); }
.t-btn:disabled { opacity: 0.4; cursor: not-allowed; }
</style>
