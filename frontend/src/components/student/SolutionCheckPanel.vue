<template>
  <section class="solution-check-panel" aria-label="Запуск и проверка решения">
    <div class="check-actions">
      <button type="button" class="btn btn-outline-secondary run-button" aria-label="Проверить примеры"
        :aria-keyshortcuts="`${shortcutKey}+Enter`" :title="`Проверить примеры · ${shortcutModifier}+Enter`"
        :disabled="!canRun || !publicTests.length" @click="runExamples">
        <AppIcon name="play" />Проверить примеры
      </button>
      <button type="button" class="btn btn-link custom-test-toggle" @click="openCustom()">Свой тест</button>
      <button type="button" class="btn btn-primary send-button" :aria-label="pendingSubmission ? 'Проверяется…' : 'Отправить решение'"
        :aria-keyshortcuts="`${shortcutKey}+Shift+Enter`" :title="`Отправить решение · ${shortcutModifier}+Shift+Enter`"
        :disabled="!canExecute || pendingSubmission" @click="send">
        <AppIcon name="send" />{{ pendingSubmission ? 'Проверяется…' : 'Отправить решение' }}
      </button>
    </div>

    <button v-if="submission && selected !== 'submission'" type="button" class="last-submission"
      @click="showSubmission">
      <span>Последняя отправка<span v-if="staleSubmission"> · предыдущая версия</span>:</span>
      <span :class="submissionTone">{{ submissionLabel }}</span>
      <span v-if="submissionCounts" class="submission-test-count">Пройдено тестов: {{ submissionCounts.passed }} из {{ submissionCounts.total }} (включая скрытые)</span>
    </button>

    <section v-if="selected" class="check-feedback" aria-label="Результат проверки">
      <button type="button" class="feedback-toggle" :aria-expanded="expanded" :aria-controls="detailsId" @click="expanded = !expanded">
        <span class="feedback-summary">
          <span class="feedback-title" :class="feedbackTone">{{ feedbackTitle }}</span>
          <span v-if="selected === 'submission' && submissionCounts" class="submission-test-count">Пройдено тестов: {{ submissionCounts.passed }} из {{ submissionCounts.total }} (включая скрытые)</span>
          <span v-if="selected === 'examples' && practiceCounts" class="practice-test-count">Пройдено примеров: {{ practiceCounts.passed }} из {{ practiceCounts.total }}</span>
          <span v-if="selected === 'submission' ? staleSubmission : stalePractice" class="feedback-stale">Предыдущая версия</span>
        </span>
        <span class="feedback-disclosure">{{ expanded ? 'Свернуть' : 'Подробнее' }}</span>
      </button>
      <div class="visually-hidden" role="status">{{ announcement }}</div>
      <div v-if="expanded" :id="detailsId" class="feedback-body">
        <template v-if="selected === 'submission'">
          <p v-if="staleSubmission" class="feedback-note">Код изменён после этой отправки. Для проверки текущей версии отправьте решение ещё раз.</p>
          <p v-if="pendingSubmission" class="feedback-note">Решение проверяется на всех тестах. Можно продолжать редактирование.</p>
          <pre v-else-if="submission?.checker_message" class="checker-feedback">{{ submission.checker_message }}</pre>
          <button v-if="submissionErrorLine && !staleSubmission && !pendingSubmission" type="button" class="btn btn-sm btn-outline-secondary" @click="$emit('focus-line', submissionErrorLine)">К строке {{ submissionErrorLine }}</button>
          <template v-if="!pendingSubmission">
            <TestResult v-for="(test, index) in publicTests" :key="`${submission?.id}:${index}`" :test="test" :index="index" />
          </template>
        </template>
        <template v-else>
          <form v-if="selected === 'custom'" class="custom-test-form" @submit.prevent="runCustom">
            <label :for="inputId">Входные данные</label>
            <textarea :id="inputId" ref="customField" v-model="customInput" class="form-control custom-input" rows="2" spellcheck="false" maxlength="65536" placeholder="Введите данные, которые программа должна прочитать" />
            <button type="submit" class="btn btn-sm btn-outline-secondary custom-run-button" :disabled="!canRun">Запустить свой тест</button>
          </form>
          <p v-if="visibleRunError" class="text-danger small" role="alert">{{ visibleRunError }}</p>
          <p v-if="practicePending" class="feedback-note">Код выполняется. Можно продолжать редактирование.</p>
          <template v-else-if="practiceResult">
            <p v-if="stalePractice" class="feedback-note">Результат относится к предыдущей версии кода или входных данных.</p>
            <p v-if="practiceResult.error_type" class="text-danger mb-2">{{ verdictLabel(practiceResult.error_type) }}</p>
            <pre v-if="practiceResult.message" class="checker-feedback">{{ practiceResult.message }}</pre>
            <button v-if="practiceErrorLine && !stalePractice" type="button" class="btn btn-sm btn-outline-secondary" @click="$emit('focus-line', practiceErrorLine)">К строке {{ practiceErrorLine }}</button>
            <TestResult v-for="(test, index) in practiceResult.tests" :key="`${practiceResult.id}:${index}`" :test="test" :index="index" :custom="selected === 'custom'" />
          </template>
        </template>
      </div>
    </section>
  </section>
</template>

<script setup>
import { computed, nextTick, reactive, ref, useId, watch } from 'vue'
import AppIcon from '../AppIcon.vue'
import TestResult from '../TestResult.vue'
import { usePracticeRun } from '../../composables/usePracticeRun'
import { verdictLabel } from '../../labels'

const props = defineProps({
  roomId: String,
  code: { type: String, default: '' },
  language: { type: String, default: 'python' },
  publicTests: { type: Array, default: () => [] },
  submission: Object,
  isChecking: Boolean,
  canSubmit: { type: Boolean, default: true },
})
const emit = defineEmits(['submit', 'practice-result', 'focus-line'])
const id = useId(), detailsId = `check-details-${id}`, inputId = `custom-input-${id}`
const selected = ref(null), expanded = ref(false), customInput = ref(''), customField = ref()
const activeRunKind = ref('examples'), awaitingSubmission = ref(false)
const results = reactive({ examples: null, custom: null })
const { result, running, error, run } = usePracticeRun(() => props.roomId)
const isMac = /Mac|iPhone|iPad/.test(navigator.platform || '')
const shortcutModifier = isMac ? '⌘' : 'Ctrl', shortcutKey = isMac ? 'Meta' : 'Control'
const canExecute = computed(() => props.canSubmit && Boolean(props.code.trim()))
const canRun = computed(() => canExecute.value && !running.value)
const pendingSubmission = computed(() => props.isChecking || awaitingSubmission.value || props.submission?.verdict === 'queued')
const staleSubmission = computed(() => Boolean(props.submission &&
  (props.submission.source_code !== props.code || props.submission.language !== props.language)))
const practiceResult = computed(() => results[selected.value] || null)
const practicePending = computed(() => running.value && activeRunKind.value === selected.value)
const stalePractice = computed(() => !practicePending.value && Boolean(practiceResult.value &&
  (practiceResult.value.source_code !== props.code || practiceResult.value.language !== props.language ||
    (selected.value === 'custom' && practiceResult.value.tests?.[0]?.input !== customInput.value))))
const visibleRunError = computed(() => activeRunKind.value === selected.value ? error.value : '')

function counts(data) {
  const { tests_passed: passed, tests_total: total } = data || {}
  return Number.isInteger(passed) && Number.isInteger(total) && passed >= 0 && total >= passed ? { passed, total } : null
}
const submissionCounts = computed(() => pendingSubmission.value ? null : counts(props.submission))
const practiceCounts = computed(() => {
  if (practicePending.value) return null
  const data = practiceResult.value, explicit = counts(data)
  if (explicit) return explicit
  return data?.tests?.length && data.tests.every(test => typeof test.passed === 'boolean')
    ? { passed: data.tests.filter(test => test.passed).length, total: data.tests.length } : null
})
const submissionLabel = computed(() => pendingSubmission.value ? 'Проверяется…' : props.submission ? verdictLabel(props.submission.verdict) : 'Решение ещё не отправлено')
const submissionTone = computed(() => pendingSubmission.value ? '' : props.submission?.verdict === 'accepted' ? 'text-success' : props.submission ? 'text-danger' : '')
const practiceFailed = data => Boolean(data?.error_type || data?.tests?.some(test => test.passed === false) ||
  (counts(data) && data.tests_passed < data.tests_total))
const feedbackTitle = computed(() => {
  if (selected.value === 'submission') return `Отправка решения · ${submissionLabel.value}`
  const title = selected.value === 'custom' ? 'Свой тест' : 'Проверка примеров'
  if (practicePending.value) return `${title} · выполняется…`
  if (visibleRunError.value) return `${title} · не удалось выполнить`
  if (practiceResult.value?.error_type) return `${title} · ${verdictLabel(practiceResult.value.error_type)}`
  if (selected.value === 'custom') return practiceResult.value ? 'Свой тест · вывод программы' : 'Свой тест · входные данные'
  return practiceCounts.value ? `${title} · ${practiceFailed(practiceResult.value) ? 'есть ошибки' : 'пройдены'}` : title
})
const feedbackTone = computed(() => selected.value === 'submission' ? submissionTone.value :
  visibleRunError.value || practiceFailed(practiceResult.value) && !practicePending.value ? 'text-danger' :
    selected.value === 'examples' && practiceCounts.value && !practicePending.value ? 'text-success' : '')
const announcement = computed(() => `${feedbackTitle.value}${selected.value === 'submission' && submissionCounts.value
  ? ` Пройдено ${submissionCounts.value.passed} из ${submissionCounts.value.total} тестов, включая скрытые.`
  : selected.value === 'examples' && practiceCounts.value ? ` Пройдено ${practiceCounts.value.passed} из ${practiceCounts.value.total} примеров.` : ''}`)
function errorLine(text) {
  const match = text?.match(/line\s+(\d+)|:(\d+):/i)
  return match ? Number(match[1] || match[2]) : null
}
const submissionErrorLine = computed(() => errorLine(props.submission?.checker_message))
const practiceErrorLine = computed(() => errorLine(practiceResult.value?.message))

watch(result, data => {
  emit('practice-result', data)
  if (!data || !['examples', 'custom'].includes(data.kind)) return
  results[data.kind] = data
  activeRunKind.value = data.kind
  if (selected.value === data.kind && data.verdict !== 'queued') expanded.value = data.kind === 'custom' || practiceFailed(data)
})
watch(error, value => { if (value && selected.value === activeRunKind.value) expanded.value = true })
watch(() => [props.submission?.id, props.submission?.verdict], () => {
  if (!props.submission) return
  awaitingSubmission.value = false
  if (!selected.value) selected.value = 'submission'
  if (selected.value === 'submission' && !pendingSubmission.value) expanded.value = props.submission.verdict !== 'accepted'
}, { immediate: true })
watch(() => props.isChecking, value => { if (!value) awaitingSubmission.value = false })
watch(() => props.roomId, () => {
  selected.value = props.submission ? 'submission' : null
  expanded.value = false
  customInput.value = ''
  results.examples = results.custom = null
  awaitingSubmission.value = false
  emit('practice-result', null)
})
function execute(kind) {
  if (!canRun.value || kind === 'examples' && !props.publicTests.length) return
  activeRunKind.value = kind
  selected.value = kind
  expanded.value = kind === 'custom'
  results[kind] = null
  run({ kind, language: props.language, source_code: props.code, input: customInput.value })
}
function runExamples() { execute('examples') }
function runCustom() { execute('custom') }
async function openCustom(input) {
  if (input !== undefined) customInput.value = input || ''
  selected.value = 'custom'
  expanded.value = true
  await nextTick()
  customField.value?.focus()
}
function showSubmission() { selected.value = 'submission'; expanded.value = true }
function send() {
  if (!canExecute.value || pendingSubmission.value) return
  selected.value = 'submission'
  expanded.value = false
  awaitingSubmission.value = true
  emit('submit')
  nextTick(() => { if (!props.isChecking) awaitingSubmission.value = false })
}
defineExpose({ runExamples, send, openCustom })
</script>

<style scoped>
.solution-check-panel { display:flex; flex-direction:column; flex:0 1 auto; min-height:0; max-height:55%; border-top:1px solid var(--app-border); background:var(--app-card); }
.check-actions { display:flex; align-items:center; flex-wrap:wrap; gap:8px; padding:8px 12px; flex:none; }
.check-actions .btn { font-size:12px; }
.check-actions .send-button { margin-left:auto; }
.last-submission { display:flex; align-items:baseline; flex-wrap:wrap; gap:3px 8px; border:0; padding:0 12px 8px; font-size:12px; text-align:left; background:none; color:var(--app-muted); flex:none; }
.last-submission:hover { color:var(--app-ink); }
.check-feedback { display:flex; flex-direction:column; min-height:0; border-top:1px solid var(--app-border); }
.feedback-toggle { display:flex; align-items:center; justify-content:space-between; gap:12px; border:0; padding:9px 12px; text-align:left; background:var(--app-bg-soft); color:var(--app-ink); font-size:12px; flex:none; }
.feedback-summary { display:flex; align-items:baseline; flex-wrap:wrap; gap:3px 10px; min-width:0; }
.feedback-title { font-weight:600; }
.feedback-disclosure, .feedback-stale { color:var(--app-muted); }
.feedback-stale { padding-left:8px; border-left:1px solid var(--app-border); }
.feedback-body { padding:10px 12px; overflow:auto; min-height:0; font-size:13px; }
.feedback-note { color:var(--app-muted); margin:0 0 8px; font-size:12px; }
.custom-test-form { display:grid; gap:7px; margin-bottom:10px; }
.custom-test-form label { font-size:12px; color:var(--app-muted); }
.custom-input { min-height:64px; font:13px/1.5 Consolas,monospace; }
.custom-run-button { justify-self:start; }
.checker-feedback { margin:0 0 8px; padding:10px; white-space:pre-wrap; overflow-wrap:anywhere; background:var(--app-field); color:var(--app-code-ink); font-size:12px; }
@media(max-width:540px) {
  .check-actions { gap:6px; padding:8px; }
  .check-actions .btn { padding:7px 9px; min-height:40px; }
  .check-actions .send-button { margin-left:0; }
  .feedback-summary { display:block; }
  .feedback-summary > span { display:block; }
  .feedback-stale { border:0; padding:0; }
  .custom-input { font-size:16px; }
}
</style>
