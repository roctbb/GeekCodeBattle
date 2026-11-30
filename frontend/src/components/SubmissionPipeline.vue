<template>
  <nav v-if="attempts.length" class="submission-pipeline" aria-label="Мои отправки">
    <span class="pipeline-label">Отправки</span><ol><li v-for="(attempt,index) in ordered" :key="attempt.id">
      <button type="button" :class="tone(attempt)" :aria-label="`Отправка ${index+1}: ${verdictLabel(attempt.verdict)}`" :title="`${verdictLabel(attempt.verdict)} · ${new Date(attempt.created_at).toLocaleTimeString('ru-RU')}`" @click="$emit('open',attempt.id)"><span aria-hidden="true">{{ attempt.verdict==='queued'?'…':attempt.verdict==='accepted'?'✓':'×' }}</span><small>{{ index+1 }}</small></button>
    </li></ol>
  </nav>
</template>
<script setup>
import { computed } from 'vue'
import { verdictLabel } from '../labels'
const props=defineProps({attempts:{type:Array,default:()=>[]}})
defineEmits(['open'])
const ordered=computed(()=>[...props.attempts].reverse())
const tone=attempt=>attempt.verdict==='queued'?'pipeline-running':attempt.verdict==='accepted'?'pipeline-passed':'pipeline-failed'
</script>
<style scoped>
.submission-pipeline{display:flex;align-items:center;gap:12px;padding:7px 12px;border-top:1px solid var(--app-border);min-height:44px;min-width:0;background:var(--app-bg-soft)}.pipeline-label{font-size:11px;color:var(--app-muted);flex:none}ol{display:flex;list-style:none;padding:0;margin:0;overflow:auto;align-items:center;min-width:0}li{display:flex;align-items:center}li+li:before{content:'';width:14px;height:1px;background:var(--app-border);flex:none}button{display:flex;align-items:center;gap:5px;border:1px solid var(--app-border);background:var(--app-card);color:var(--app-muted);border-radius:3px;padding:3px 7px;min-height:28px;white-space:nowrap}button:hover,button:focus-visible{outline:1px solid var(--app-brand);outline-offset:1px}small{font-size:10px;font-variant-numeric:tabular-nums}.pipeline-passed{color:var(--app-success);border-color:var(--app-success-border)}.pipeline-failed{color:var(--app-danger);border-color:var(--app-danger-border)}.pipeline-running{color:var(--app-brand);border-color:var(--app-brand-border)}
</style>
