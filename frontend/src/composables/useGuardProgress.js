import { computed, reactive } from 'vue'

const pending = reactive({ lan: 0, policy: 0 })

export const guardProgress = computed(() => pending.policy
  ? 'Guard применяет ограничение интернета…'
  : pending.lan ? 'Проверяем подключение к сети exam…' : '')

export async function withGuardProgress(phase, action) {
  pending[phase]++
  try { return await action() }
  finally { pending[phase]-- }
}
