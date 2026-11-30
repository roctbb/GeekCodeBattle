<template>
  <section class="mb-4" aria-label="Честный режим">
    <h3 class="h6">Честный режим</h3>
    <p class="text-muted small">Вход только из сети exam выбранного кабинета. Guard ограничит интернет на устройстве ученика до выхода из лобби или остановки батла.</p>
    <p v-if="disabled" class="text-muted small">Изменить режим можно до открытия лобби или после остановки батла.</p>
    <form @submit.prevent="save">
      <label class="d-flex gap-2 align-items-center mb-3">
        <input v-model="enabled" type="checkbox" :disabled="disabled || saving" @change="enabled && loadRooms()" />
        Включить честный режим
      </label>
      <div v-if="enabled" class="mb-3">
        <label for="fair-mode-room" class="form-label small">Кабинет Guard</label>
        <select id="fair-mode-room" v-model="roomId" class="form-select" :disabled="disabled || saving || loading">
          <option value="">Выберите кабинет</option>
          <option v-for="room in rooms" :key="room.id" :value="room.id">{{ room.name }}</option>
        </select>
        <button v-if="!disabled" type="button" class="btn btn-link btn-sm px-0" :disabled="loading" @click="loadRooms">Обновить кабинеты</button>
      </div>
      <button v-if="!disabled" class="btn btn-primary" :disabled="saving || loading || (enabled && !roomId)">Сохранить режим</button>
    </form>
    <p v-if="error" class="text-danger small mt-2" role="alert">{{ error }}</p>
    <p v-if="notice" class="text-success small mt-2" role="status">{{ notice }}</p>
  </section>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import api from '../../api'
const props = defineProps({ battle: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const enabled = ref(false), roomId = ref(''), rooms = ref([]), loading = ref(false), saving = ref(false), error = ref(''), notice = ref('')
const disabled = computed(() => !['draft', 'stopped'].includes(props.battle.status))
watch([() => props.battle.id, () => props.battle.fair_mode, () => props.battle.guard_room_id], () => {
  enabled.value = Boolean(props.battle.fair_mode)
  roomId.value = props.battle.guard_room_id || ''
  error.value = ''; notice.value = ''
  if (enabled.value) loadRooms()
}, { immediate: true })
async function loadRooms() {
  if (loading.value) return
  loading.value = true; error.value = ''
  try {
    const { data } = await api.get('/guard/rooms')
    rooms.value = data.items || []
    if (!rooms.value.length) error.value = 'Нет доступных кабинетов Guard.'
  } catch (e) { error.value = e.response?.data?.error?.message || 'Не удалось загрузить кабинеты Guard.' }
  finally { loading.value = false }
}
async function save() {
  if (saving.value || disabled.value) return
  saving.value = true; error.value = ''; notice.value = ''
  try {
    const { data } = await api.put(`/battles/${props.battle.id}/fair-mode`, { fair_mode: enabled.value, guard_room_id: enabled.value ? roomId.value : null })
    emit('saved', data)
    notice.value = 'Режим сохранён'
  } catch (e) { error.value = e.response?.data?.error?.message || 'Не удалось сохранить режим.' }
  finally { saving.value = false }
}
</script>
