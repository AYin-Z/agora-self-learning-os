<script setup lang="ts">
import { RouterView } from 'vue-router'
</script>

<template>
  <div class="app-shell">
    <header class="top-bar">
      <router-link to="/" class="logo">🏛️ Agora</router-link>
      <span class="subtitle">自学操作系统 · 琥珀时代</span>
    </header>
    <main>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
  background: #0a0f1a;
  color: #e2e8f0;
  font-family: system-ui, -apple-system, sans-serif;
}
.top-bar {
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 16px 24px;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  background: rgba(255,255,255,0.02);
}
.logo {
  font-size: 20px;
  font-weight: 700;
  color: #e2e8f0;
  text-decoration: none;
}
.subtitle {
  font-size: 13px;
  color: #64748b;
}
main {
  max-width: 1400px;
  margin: 0 auto;
}
</style>
