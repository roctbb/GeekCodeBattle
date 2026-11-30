<template>
  <div class="submission-controls">
    <div class="submission-actions"><button type="button" class="btn btn-primary send-button" :aria-label="pending?'Проверяется…':'Отправить решение'" :aria-keyshortcuts="`${shortcutKey}+Enter ${shortcutKey}+Shift+Enter`" :title="`Отправить решение · ${shortcutModifier}+Enter`" :disabled="!canSend" @click="send"><AppIcon name="send" />{{ pending?'Проверяется…':'Отправить решение' }}</button></div>
    <div v-if="pending" class="submission-progress"><ExecutionProgress :progress="submission?.execution_progress" /></div>
    <SubmissionPipeline :attempts="history" @open="reportId=$event" />
    <SubmissionReportDialog v-if="report" :attempt="report" @close="reportId=null" @restore="$emit('restore',$event);reportId=null" />
  </div>
</template>
<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import api from '../api'
import AppIcon from './AppIcon.vue'
import ExecutionProgress from './ExecutionProgress.vue'
import SubmissionPipeline from './SubmissionPipeline.vue'
import SubmissionReportDialog from './SubmissionReportDialog.vue'
const props=defineProps({roomId:String,taskId:String,code:String,language:String,submission:Object,isChecking:Boolean,canSubmit:{type:Boolean,default:true},attempts:{type:Array,default:()=>[]},historyUrl:String})
const emit=defineEmits(['submit','restore'])
const reportId=ref(null),fetched=ref([])
const pending=computed(()=>props.isChecking||props.submission?.verdict==='queued')
const canSend=computed(()=>props.canSubmit&&!pending.value&&Boolean(props.code?.trim()))
const isMac=/Mac|iPhone|iPad/.test(navigator.platform||''),shortcutKey=isMac?'Meta':'Control',shortcutModifier=isMac?'⌘':'Ctrl'
function send(){if(canSend.value)emit('submit')}
let generation=0,disposed=false
const history=computed(()=>{
  const rows=new Map([...fetched.value,...props.attempts].map(s=>[s.id,s]))
  if(props.submission?.id)rows.set(props.submission.id,{...rows.get(props.submission.id),...props.submission})
  return [...rows.values()].sort((a,b)=>(Date.parse(b.created_at)||0)-(Date.parse(a.created_at)||0))
})
const report=computed(()=>history.value.find(s=>s.id===reportId.value)||null)
watch(()=>[props.roomId,props.taskId],()=>{reportId.value=null;fetched.value=[]})
watch([()=>props.historyUrl,()=>props.submission?.id,()=>props.submission?.verdict],async()=>{
  const version=++generation
  if(!props.historyUrl)return
  try{const response=await api.get(props.historyUrl);if(!disposed&&version===generation&&Array.isArray(response.data))fetched.value=response.data}catch{}
},{immediate:true})
onUnmounted(()=>{disposed=true;generation++})
defineExpose({send})
</script>
<style scoped>
.submission-controls{display:flex;flex-direction:column;flex:none;min-height:0;border-top:1px solid var(--app-border);background:var(--app-card)}.submission-actions{display:flex;justify-content:flex-end;padding:8px 12px}.send-button{font-size:12px}.submission-progress{padding:0 12px;border-top:1px solid var(--app-border)}.submission-controls :deep(.submission-pipeline){flex:none}
</style>
