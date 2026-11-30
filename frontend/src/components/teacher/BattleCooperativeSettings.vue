<template>
  <form class="coop-settings" @submit.prevent="save">
    <h2 class="h6">Оборона колонии · до 6 игроков</h2>
    <label class="form-label mt-2">Длительность, минут<input v-model.number="minutes" class="form-control mt-1" type="number" min="5" max="180" :disabled="Boolean(battle.started_at) || saving" required /></label>
    <button v-if="!battle.started_at" class="btn btn-outline-secondary" :disabled="saving || !Number.isInteger(minutes) || minutes<5 || minutes>180">Сохранить</button>
    <p v-else class="small text-muted mb-0">Продлить матч можно во вкладке «Общее поле».</p>
    <p v-if="error" class="text-danger small mt-2" role="alert">{{ error }}</p>
  </form>
</template>
<script setup>
import { ref, watch } from 'vue'
import api from '../../api'
const props=defineProps({battle:{type:Object,required:true}}),emit=defineEmits(['saved'])
const minutes=ref(30),saving=ref(false),error=ref('')
watch(()=>props.battle,()=>{minutes.value=props.battle.duration_seconds/60},{immediate:true})
async function save(){saving.value=true;error.value='';try{const {data}=await api.patch(`/battles/${props.battle.id}`,{duration_seconds:minutes.value*60});emit('saved',data)}catch(e){error.value=e.response?.data?.error?.message||'Не удалось сохранить длительность.'}finally{saving.value=false}}
</script>
<style scoped>.coop-settings{padding:18px 0;border-bottom:1px solid var(--app-border);margin-bottom:20px}.coop-settings input{max-width:180px}.coop-settings button{margin-left:12px}</style>
