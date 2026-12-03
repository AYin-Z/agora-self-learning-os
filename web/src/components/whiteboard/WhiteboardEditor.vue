<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, computed } from 'vue'

const emit = defineEmits<{ send: [text: string] }>()

// ── 仿真参数（抛体运动）──
const v0 = ref(20)       // 初速度 m/s
const angle = ref(45)    // 仰角 °
const G = 9.8

const canvas = ref<HTMLCanvasElement | null>(null)
const playing = ref(false)
const t = ref(0)         // 当前仿真时刻
const MAX_T = 4
let rafId = 0
let lastTs = 0
const track: { x: number; y: number }[] = []

// 理论轨迹
const v0x = computed(() => v0.value * Math.cos((angle.value * Math.PI) / 180))
const v0y = computed(() => v0.value * Math.sin((angle.value * Math.PI) / 180))
const T = computed(() => (2 * v0y.value) / G)          // 全程时间
const R = computed(() => (v0.value ** 2 * Math.sin((2 * angle.value * Math.PI) / 180)) / G)  // 射程
const H = computed(() => (v0y.value ** 2) / (2 * G))    // 最大高度

function posAt(time: number) {
  return { x: v0x.value * time, y: v0y.value * time - 0.5 * G * time * time }
}

const W = 560, HGT = 320, PAD = 40, SCALE = 6 // px per meter

function draw() {
  const c = canvas.value
  if (!c) return
  const ctx = c.getContext('2d')!
  ctx.clearRect(0, 0, W, HGT)

  // 地面
  ctx.strokeStyle = 'rgba(148,163,184,0.35)'
  ctx.beginPath()
  ctx.moveTo(0, HGT - PAD)
  ctx.lineTo(W, HGT - PAD)
  ctx.stroke()

  // 理论轨迹（虚线）
  ctx.setLineDash([4, 4])
  ctx.strokeStyle = 'rgba(96,165,250,0.5)'
  ctx.beginPath()
  const steps = 100
  for (let i = 0; i <= steps; i++) {
    const { x, y } = posAt((i / steps) * Math.min(T.value, MAX_T))
    const px = PAD + x * SCALE
    const py = HGT - PAD - y * SCALE
    if (i === 0) ctx.moveTo(px, py)
    else ctx.lineTo(px, py)
  }
  ctx.stroke()
  ctx.setLineDash([])

  // 实弹轨迹
  if (track.length > 1) {
    ctx.strokeStyle = '#a78bfa'
    ctx.lineWidth = 2
    ctx.beginPath()
    track.forEach((p, i) => {
      const px = PAD + p.x * SCALE
      const py = HGT - PAD - p.y * SCALE
      if (i === 0) ctx.moveTo(px, py)
      else ctx.lineTo(px, py)
    })
    ctx.stroke()
    ctx.lineWidth = 1
  }

  // 小球
  const cur = posAt(t.value)
  const cx = PAD + cur.x * SCALE
  const cy = Math.min(HGT - PAD, HGT - PAD - cur.y * SCALE)
  if (cur.y >= 0 && cur.x * SCALE < W - PAD) {
    ctx.beginPath()
    ctx.arc(cx, cy, 5, 0, Math.PI * 2)
    ctx.fillStyle = '#60a5fa'
    ctx.fill()
  }

  // 标注
  ctx.fillStyle = 'rgba(148,163,184,0.8)'
  ctx.font = '11px ui-monospace, monospace'
  ctx.fillText(`t=${t.value.toFixed(2)}s`, 10, 16)
  ctx.fillText(`射程理论值 R=${R.value.toFixed(1)}m`, 10, HGT - 8)
}

function frame(ts: number) {
  if (!lastTs) lastTs = ts
  const dt = Math.min(0.05, (ts - lastTs) / 1000)
  lastTs = ts
  t.value += dt
  const cur = posAt(t.value)
  if (cur.y >= 0) track.push({ x: cur.x, y: cur.y })
  if (t.value >= Math.min(T.value, MAX_T)) { stop(); return }
  draw()
  rafId = requestAnimationFrame(frame)
}

function play() {
  if (playing.value) return
  reset()
  playing.value = true
  lastTs = 0
  rafId = requestAnimationFrame(frame)
}

function stop() {
  playing.value = false
  cancelAnimationFrame(rafId)
  draw()
}

function reset() {
  cancelAnimationFrame(rafId)
  t.value = 0
  track.length = 0
  playing.value = false
  draw()
}

function sendSnapshot() {
  const note = `我在物理白板上仿真了抛体运动：初速度 ${v0.value} m/s，仰角 ${angle.value}°，理论射程约 ${R.value.toFixed(1)} 米、最大高度约 ${H.value.toFixed(1)} 米。`
  emit('send', note)
}

onMounted(() => {
  draw()
  window.addEventListener('resize', draw)
})
onBeforeUnmount(() => {
  cancelAnimationFrame(rafId)
  window.removeEventListener('resize', draw)
})
</script>

<template>
  <div class="whiteboard">
    <div class="wb-head">
      <span class="wb-title">⚗ 物理仿真白板 · 抛体运动</span>
      <span class="wb-tip">调整参数 → 播放 → 观察轨迹 → 发送给助教评估</span>
    </div>
    <canvas ref="canvas" :width="W" :height="HGT" class="canvas" />
    <div class="controls">
      <label class="ctl">
        <span>初速度 <b class="mono">{{ v0 }} m/s</b></span>
        <input type="range" min="5" max="40" step="1" v-model.number="v0" @input="reset" />
      </label>
      <label class="ctl">
        <span>仰角 <b class="mono">{{ angle }}°</b></span>
        <input type="range" min="10" max="80" step="1" v-model.number="angle" @input="reset" />
      </label>
      <div class="buttons">
        <button class="btn primary" @click="play" :disabled="playing">▶ 播放</button>
        <button class="btn" @click="reset">重置</button>
        <button class="btn accent" @click="sendSnapshot">📨 发送给助教</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.whiteboard {
  border: var(--hairline);
  border-radius: var(--radius);
  background: var(--bg-card);
  padding: 12px;
  margin: 8px 0;
}
.wb-head { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 8px; flex-wrap: wrap; gap: 4px; }
.wb-title { font-size: 13px; font-weight: 600; color: var(--text); }
.wb-tip { font-size: 11px; color: var(--text-3); }
.canvas {
  width: 100%;
  height: auto;
  background: radial-gradient(ellipse at top, rgba(96, 165, 250, 0.05), transparent 70%), var(--bg);
  border: var(--hairline);
  border-radius: var(--radius-sm);
}
.controls { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; }
.ctl { display: flex; flex-direction: column; gap: 2px; }
.ctl span { font-size: 11px; color: var(--text-2); }
.ctl b { color: var(--text); font-weight: 600; }
.ctl input[type='range'] { accent-color: var(--brand); }
.buttons { display: flex; gap: 8px; }
.btn {
  font-size: 12px;
  padding: 6px 14px;
  border-radius: var(--radius-sm);
  border: var(--hairline);
  background: rgba(255, 255, 255, 0.03);
  color: var(--text-2);
  cursor: pointer;
  transition: all 0.15s;
}
.btn:hover { color: var(--text); border-color: var(--border-strong); }
.btn.primary { background: var(--brand-grad); color: #fff; border: none; font-weight: 600; }
.btn.primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn.accent { background: rgba(52, 211, 153, 0.12); color: var(--ok); border-color: rgba(52, 211, 153, 0.3); }
.btn.accent:hover { background: rgba(52, 211, 153, 0.2); }
</style>
