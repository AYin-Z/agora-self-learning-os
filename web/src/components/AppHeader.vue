<script setup lang="ts">
defineProps<{ backHref?: string; backLabel?: string }>()
</script>

<template>
  <header class="app-header">
    <router-link to="/" class="logo">Agora</router-link>
    <span class="subtitle">自学操作系统 · 方法论框架在线</span>
    <div class="spacer" />
    <router-link v-if="backHref" :to="backHref" class="back">{{ backLabel || '← 房间走廊' }}</router-link>
  </header>
</template>

<style scoped>
.app-header {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 56px;
  padding: 0 24px;
  border-bottom: var(--hairline);
  background: rgba(255, 255, 255, 0.02);
  backdrop-filter: blur(8px);
  position: sticky;
  top: 0;
  z-index: 20;
}
.logo {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.3px;
  background: var(--brand-grad);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  text-decoration: none;
}
.subtitle {
  font-size: 12px;
  color: var(--text-3);
}
.spacer { flex: 1; }
.back {
  font-size: 13px;
  color: var(--text-2);
  text-decoration: none;
  padding: 5px 12px;
  border: var(--hairline);
  border-radius: var(--radius-sm);
  transition: all 0.15s;
}
.back:hover { color: var(--text); border-color: var(--border-strong); background: var(--bg-hover); }
</style>
