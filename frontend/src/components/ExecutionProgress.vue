<template>
  <div class="execution-progress" role="status" aria-live="polite">
    <div><strong>{{ label }}</strong><span v-if="progress?.total">{{ progress.completed }} / {{ progress.total }}</span></div>
    <progress :value="progress?.total ? progress.completed : undefined" :max="progress?.total || 1" :aria-label="label"></progress>
  </div>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ progress: Object })
const phases = { queued:'В очереди на проверку', preparing:'Подготовка', compiling:'Компиляция', testing:'Проверка тестов', grading:'Оценка решения', publishing:'Сохранение результата', completed:'Получаем результат', error:'Ошибка проверки' }
const label = computed(() => phases[props.progress?.phase] || 'В очереди на проверку')
</script>
<style scoped>
.execution-progress{padding:10px 0;color:var(--app-ink)}.execution-progress>div{display:flex;justify-content:space-between;gap:12px;font-size:12px}.execution-progress span{font-variant-numeric:tabular-nums;color:var(--app-muted)}progress{display:block;width:100%;height:4px;margin-top:8px;accent-color:var(--app-brand)}
</style>
