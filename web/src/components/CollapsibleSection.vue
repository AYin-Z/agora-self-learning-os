<script setup lang="ts">
import { ref, watch } from 'vue'

const props = withDefaults(defineProps<{
  title: string
  defaultOpen?: boolean
  hint?: string
}>(), { defaultOpen: true, hint: '' })

const open = ref(props.defaultOpen)
watch(() => props.defaultOpen, v => (open.value = v))
</script>

<template>
  <section class="collapsible">
    <button class="head" @click="open = !open" :aria-expanded="open">
      <span class="chevron" :class="{ open }">▸</span>
      <span class="title">{{ title }}</span>
      <span v-if="hint" class="hint">{{ hint }}</span>
    </button>
    <div v-show="open" class="body"><slot /></div>
  </section>
</template>

<style scoped>
.collapsible { border-bottom: var(--hairline); }
.head {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 9px 12px;
  background: none;
  border: none;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-2);
  text-align: left;
  transition: background 0.15s;
}
.head:hover { background: var(--bg-hover); }
.chevron { font-size: 10px; transition: transform 0.2s; color: var(--text-3); }
.chevron.open { transform: rotate(90deg); }
.hint { margin-left: auto; font-weight: 400; font-size: 11px; color: var(--text-3); }
.body { padding: 0 12px 12px; }
</style>
