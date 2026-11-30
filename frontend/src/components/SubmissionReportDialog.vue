<template>
  <dialog ref="dialog" class="submission-dialog" aria-labelledby="submission-report-title" @cancel.prevent="$emit('close')" @click="backdrop">
    <header><div><h2 id="submission-report-title">Отчёт о посылке</h2><p>{{ new Date(attempt.created_at).toLocaleString('ru-RU') }} · {{ attempt.language==='cpp'?'C++17':'Python 3' }}</p></div><button type="button" aria-label="Закрыть отчёт" @click="$emit('close')">×</button></header>
    <div class="report-body">
      <div class="report-verdict" :class="attempt.verdict==='accepted'?'report-accepted':attempt.verdict==='queued'?'':'report-rejected'"><strong>{{ verdictLabel(attempt.verdict) }}</strong><span v-if="Number.isInteger(attempt.tests_passed) && Number.isInteger(attempt.tests_total)">{{ attempt.tests_passed }} из {{ attempt.tests_total }} тестов пройдено</span></div>
      <ExecutionProgress v-if="attempt.verdict==='queued'" :progress="attempt.execution_progress" />
      <p v-if="attempt.accepted_after_cooperative_finish" class="report-message">Принято после завершения матча. Башня не начислена.</p>
      <template v-else><pre v-if="message" class="report-message">{{ message }}</pre><SubmissionTestReport :tests="attempt.tests || []" /></template>
      <details v-if="attempt.source_code != null" class="report-source"><summary>Отправленный код</summary><pre>{{ attempt.source_code }}</pre><button type="button" class="btn btn-sm btn-outline-secondary" @click="$emit('restore',attempt)">Вернуть код в редактор</button></details>
    </div>
  </dialog>
</template>
<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { verdictLabel } from '../labels'
import ExecutionProgress from './ExecutionProgress.vue'
import SubmissionTestReport from './SubmissionTestReport.vue'
const props=defineProps({attempt:{type:Object,required:true}})
const message=computed(()=>{const text=props.attempt.comment||props.attempt.checker_message||'';return ['Все тесты пройдены.','Не все тесты пройдены.'].includes(text)?'':text})
const emit=defineEmits(['close','restore']),dialog=ref()
let previousFocus
onMounted(()=>{previousFocus=document.activeElement;if(dialog.value.showModal)dialog.value.showModal();else dialog.value.setAttribute('open','')})
onUnmounted(()=>previousFocus?.isConnected&&previousFocus.focus())
function backdrop(event){if(event.target!==dialog.value)return;const rect=dialog.value.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)emit('close')}
</script>
<style scoped>
.submission-dialog{padding:0;margin:auto;width:min(960px,calc(100vw - 32px));max-height:88dvh;border:1px solid var(--app-border);border-top:2px solid var(--app-brand);border-radius:3px;background:var(--app-card);color:var(--app-ink)}.submission-dialog::backdrop{background:#0009}.submission-dialog>header{display:flex;justify-content:space-between;align-items:flex-start;padding:16px 20px;border-bottom:1px solid var(--app-border)}h2{font-size:18px;margin:0}header p{font-size:11px;color:var(--app-muted);margin:5px 0 0}header>button{padding:0 3px;border:0;background:none;color:var(--app-muted);font-size:24px;line-height:1}.report-body{padding:16px 20px;overflow:auto}.report-verdict{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:15px;margin-bottom:12px}.report-verdict span{font-size:12px;color:var(--app-muted)}.report-accepted strong{color:var(--app-success)}.report-rejected strong{color:var(--app-danger)}.report-message{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;color:var(--app-muted);margin-bottom:12px}.report-source{margin-top:20px;font-size:12px}.report-source summary{color:var(--app-muted);cursor:pointer}pre{background:var(--app-code-bg);color:var(--app-code-ink);padding:10px;overflow:auto;max-height:350px;margin:10px 0;font:12px/1.6 Consolas,monospace}
</style>
