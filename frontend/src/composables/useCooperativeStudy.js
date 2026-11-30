import { onMounted, onUnmounted, ref, watch } from 'vue'
import api from '../api'

// Selection and visibility count thinking time, without tracking keystrokes.
export function useCooperativeStudy({ battleId, taskId, enabled }) {
  const visible = ref(document.visibilityState !== 'hidden')
  // randomUUID is restricted to secure contexts; timing must also work on LAN HTTP.
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = [...bytes].map(n => n.toString(16).padStart(2, '0')).join('')
  const clientId = `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`
  let sequence = 0, timer, disposed = false, currentTask = null, inFlight = null
  const selected = () => enabled() && visible.value ? taskId() || null : null

  function send(task, activate) {
    const body = { client_id: clientId, sequence: ++sequence, task_id: task, activate }
    // The server rejects stale sequences, including requests reordered during a switch.
    const pending = Promise.resolve().then(() => api.post(`/battles/${battleId()}/cooperative/study`, body, { timeout: 5000 }))
      .catch(() => {}) // Missing measurements must not prevent a grading submission.
      .finally(() => { if (inFlight === pending) inFlight = null })
    inFlight = pending
    return pending
  }
  function selectionChanged() {
    const task = selected()
    if (task === currentTask) return
    currentTask = task
    send(task, !!task)
  }
  function visibilityChanged() { visible.value = document.visibilityState !== 'hidden' }
  function pageHidden() { if (currentTask) { currentTask = null; send(null, false) } }
  const stop = watch([taskId, enabled, visible], selectionChanged)
  onMounted(() => {
    document.addEventListener('visibilitychange', visibilityChanged)
    window.addEventListener('pagehide', pageHidden)
    window.addEventListener('pageshow', selectionChanged)
    selectionChanged()
    timer = setInterval(() => { if (!disposed && currentTask && !inFlight) send(currentTask, false) }, 10000)
  })
  onUnmounted(() => {
    disposed = true
    stop()
    clearInterval(timer)
    document.removeEventListener('visibilitychange', visibilityChanged)
    window.removeEventListener('pagehide', pageHidden)
    window.removeEventListener('pageshow', selectionChanged)
    pageHidden()
  })
  return { async flush() { selectionChanged(); if (inFlight) await inFlight; if (selected()) await send(selected(), false) } }
}
