<template>
  <div class="coop-notifications" role="log" aria-live="polite" aria-label="Решённые задачи">
    <article v-for="item in visible" :key="item.id" class="coop-notification">
      <AppIcon name="check" />
      <div><strong>{{ item.user_id === meId ? 'Вы решили задачу' : `${item.name} — задача решена` }}</strong><span>{{ item.title }}</span></div>
      <button type="button" aria-label="Закрыть уведомление" @click="$emit('dismiss', item.id)">×</button>
    </article>
  </div>
</template>
<script setup>
import { computed, onUnmounted, watch } from 'vue'
import AppIcon from '../AppIcon.vue'
const props = defineProps({ items: { type: Array, default: () => [] }, meId: String })
const emit = defineEmits(['dismiss'])
const visible = computed(() => props.items.slice(0, 3))
const timers = new Map()
watch(visible, items => {
  const ids = new Set(items.map(item => item.id))
  for (const [id, timer] of timers) if (!ids.has(id)) { clearTimeout(timer); timers.delete(id) }
  for (const item of items) if (!timers.has(item.id)) timers.set(item.id, setTimeout(() => emit('dismiss', item.id), 5000))
}, { immediate: true })
onUnmounted(() => { for (const timer of timers.values()) clearTimeout(timer) })
</script>
<style scoped>
.coop-notifications{position:fixed;right:18px;top:82px;z-index:1100;display:grid;gap:8px;width:min(340px,calc(100vw - 36px));pointer-events:none}
.coop-notification{display:flex;align-items:flex-start;gap:10px;padding:12px;background:var(--app-card);color:var(--app-ink);border:1px solid var(--app-border);border-left:3px solid var(--app-brand);border-radius:5px;box-shadow:0 4px 16px #0002;pointer-events:auto;font-size:12px}
.coop-notification>.app-icon{color:var(--app-brand);margin-top:3px}.coop-notification>div{flex:1;min-width:0}.coop-notification strong,.coop-notification span{display:block;overflow-wrap:anywhere}.coop-notification strong{font-weight:500}.coop-notification span{color:var(--app-muted);margin-top:3px}.coop-notification button{border:0;background:none;color:var(--app-muted);font-size:20px;line-height:1;padding:0 2px}
</style>
