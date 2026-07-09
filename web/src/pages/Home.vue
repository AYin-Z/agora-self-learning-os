<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { listTemplates, listRooms, createRoom, type Template, type Room } from '../api'

const router = useRouter()
const templates = ref<Template[]>([])
const rooms = ref<Room[]>([])
const loading = ref(true)
const creating = ref('')
const showCreate = ref(false)

onMounted(async () => {
  const [tRes, rRes] = await Promise.all([
    listTemplates(),
    listRooms(),
  ])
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
</script>

<template>
  <div class="home">
    <!-- 英雄区 -->
    <div class="hero">
      <h1>想学什么？</h1>
      <p class="hero-desc">选择一个领域，Agora 为你构建专属学习空间</p>
    </div>

    <!-- 已有房间 -->
    <section v-if="rooms.length > 0" class="section">
      <h2>你的房间</h2>
      <div class="room-grid">
        <div v-for="r in rooms" :key="r.id" class="room-card" @click="router.push(`/learn/${r.id}`)">
          <div class="room-domain">{{ r.domain }}</div>
          <div class="room-meta">
            <span :class="['status', r.status]">{{ r.status === 'active' ? '学习中' : r.status === 'completed' ? '已完成' : r.status }}</span>
            <span>阶段 {{ r.current_stage + 1 }}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 模板列表 -->
    <section class="section">
      <h2>选择领域模板</h2>
      <div v-if="loading" class="empty">加载中...</div>
      <div v-else class="template-grid">
        <div v-for="t in templates" :key="t._id" class="template-card" @click="doCreate(t._id)">
          <div class="t-icon">{{ { python: '🐍', calculus: '📐', english: '🗣️', physics: '⚛️', writing: '✍️' }[t._id] || '📚' }}</div>
          <div class="t-info">
            <div class="t-name">{{ t.domain }}</div>
            <div class="t-desc">{{ t.description || `${t.pedagogy_flow?.length || 0} 个学习阶段` }}</div>
          </div>
          <button class="t-btn" :disabled="creating === t._id">
            {{ creating === t._id ? '创建中...' : '开始学习' }}
          </button>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.home { padding: 24px; }
.hero { text-align: center; padding: 60px 20px 40px; }
.hero h1 { font-size: 36px; font-weight: 700; margin: 0 0 8px; background: linear-gradient(135deg, #60a5fa, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.hero-desc { font-size: 16px; color: #64748b; margin: 0; }

.section { margin-top: 32px; }
.section h2 { font-size: 18px; font-weight: 600; margin: 0 0 16px; }
.empty { text-align: center; padding: 40px; color: #64748b; }

.room-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
.room-card {
  background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08);
  border-radius: 12px; padding: 20px; cursor: pointer; transition: border-color 0.2s;
}
.room-card:hover { border-color: rgba(96,165,250,0.4); }
.room-domain { font-size: 16px; font-weight: 600; margin-bottom: 8px; }
.room-meta { display: flex; gap: 12px; font-size: 13px; color: #64748b; }
.status { padding: 2px 8px; border-radius: 4px; font-size: 12px; }
.status.active { background: rgba(52,211,153,0.15); color: #34d399; }
.status.completed { background: rgba(96,165,250,0.15); color: #60a5fa; }

.template-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }
.template-card {
  display: flex; align-items: center; gap: 14px;
  background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08);
  border-radius: 12px; padding: 20px; cursor: pointer; transition: all 0.2s;
}
.template-card:hover { border-color: rgba(167,139,250,0.4); transform: translateY(-1px); }
.t-icon { font-size: 32px; }
.t-info { flex: 1; }
.t-name { font-size: 16px; font-weight: 600; }
.t-desc { font-size: 13px; color: #64748b; margin-top: 2px; }
.t-btn {
  padding: 8px 16px; border: 1px solid rgba(167,139,250,0.4); border-radius: 8px;
  background: transparent; color: #a78bfa; font-size: 13px; font-weight: 500;
  cursor: pointer; transition: background 0.2s; white-space: nowrap;
}
.t-btn:hover:not(:disabled) { background: rgba(167,139,250,0.1); }
.t-btn:disabled { opacity: 0.4; cursor: not-allowed; }
</style>
