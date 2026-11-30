<template>
  <select v-if="allowed.length>1" :id="id" class="form-select form-select-sm" :value="modelValue" aria-label="Язык" @change="$emit('update:modelValue',$event.target.value)"><option v-for="language in allowed" :key="language" :value="language">{{ labels[language] }}</option></select>
  <span v-else :id="id" class="fixed-language" aria-label="Язык решения">{{ labels[allowed[0]] }}</span>
</template>
<script setup>
import { computed, watch } from 'vue'
const props=defineProps({id:String,modelValue:String,languages:Array})
const emit=defineEmits(['update:modelValue'])
const labels={python:'Python 3',cpp:'C++17'}
const allowed=computed(()=>props.languages?.length?props.languages:['python','cpp'])
watch([allowed,()=>props.modelValue],()=>{if(!allowed.value.includes(props.modelValue))emit('update:modelValue',allowed.value[0])},{immediate:true})
</script>
<style scoped>
.fixed-language{color:var(--app-ink);font-size:12px;font-weight:600;white-space:nowrap}select{font-size:12px;width:auto}
</style>
