<template>
  <div class="test-report" aria-label="Результаты тестов">
    <table v-if="tests.length"><thead><tr><th scope="col">Тест</th><th scope="col">Результат</th><th scope="col">Доступ</th><th><span class="visually-hidden">Данные теста</span></th></tr></thead><tbody>
      <template v-for="(test,index) in tests" :key="index">
        <tr><th scope="row">№ {{ test.number || index+1 }}</th><td><span :class="test.passed===true?'report-pass':test.passed===false?'report-fail':'report-unknown'">{{ test.verdict==='skipped'?'Не проверялось':test.passed===true?'✓ Пройден':test.passed===false?'× Не пройден':'Нет данных' }}</span></td><td class="report-access">{{ test.hidden?'Скрытый':'Открытый' }}</td><td class="report-control"><button v-if="!test.hidden" type="button" :aria-expanded="opened.has(index)" :aria-controls="`${id}-${index}`" @click="toggle(index)">{{ opened.has(index)?'Свернуть':'Данные' }}</button></td></tr>
        <tr v-if="!test.hidden && opened.has(index)" :id="`${id}-${index}`" class="report-detail"><td colspan="4"><div class="report-data"><label>Ввод<pre>{{ test.input || '(пусто)' }}</pre></label><label>Ожидалось<pre>{{ test.expected ?? '(нет эталона)' }}</pre></label><label>Получено<pre>{{ test.actual ?? 'Вывод не сохранён' }}</pre></label></div><pre v-if="test.error" class="report-error">{{ test.error }}</pre></td></tr>
      </template>
    </tbody></table>
    <p v-else class="report-unavailable">Подробности отдельных тестов не сохранены.</p>
  </div>
</template>
<script setup>
import { ref, useId, watch } from 'vue'
const props=defineProps({tests:{type:Array,default:()=>[]}})
const id=`test-report-${useId()}`,opened=ref(new Set())
function toggle(index){const next=new Set(opened.value);next.has(index)?next.delete(index):next.add(index);opened.value=next}
watch(()=>props.tests,()=>{const failed=props.tests.findIndex(t=>t.passed===false&&!t.hidden);opened.value=new Set(failed>=0?[failed]:[])},{immediate:true})
</script>
<style scoped>
.test-report{font-size:12px}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:8px 10px;border-bottom:1px solid var(--app-border);vertical-align:top}thead th{font-weight:500;color:var(--app-muted)}tbody th{font-weight:500;white-space:nowrap}.report-pass{color:var(--app-success)}.report-fail{color:var(--app-danger)}.report-unknown,.report-access{color:var(--app-muted)}.report-control{text-align:right}button{border:0;background:none;color:var(--app-brand);padding:0;text-decoration:underline;text-underline-offset:3px}.report-detail td{background:var(--app-bg-soft);padding:10px}.report-data{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}label{min-width:0;color:var(--app-muted);font-size:11px}pre{margin:5px 0 0;padding:8px;max-height:200px;overflow:auto;background:var(--app-code-bg);color:var(--app-code-ink);font:12px/1.5 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}.report-error{color:var(--app-danger)}.report-unavailable{color:var(--app-muted);margin:0}@media(max-width:600px){th,td{padding:8px 5px}.report-data{grid-template-columns:1fr}.report-data pre{max-height:140px}}
</style>
