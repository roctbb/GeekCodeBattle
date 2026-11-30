import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { defineComponent, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import api from '../api'
import { useCooperativeStudy } from './useCooperativeStudy'

vi.mock('../api', () => ({ default: { post: vi.fn() } }))
let wrapper, task, enabled, study
function open() {
  task = ref('easy'); enabled = ref(true)
  wrapper = mount(defineComponent({
    setup() { study = useCooperativeStudy({ battleId: () => 'battle', taskId: () => task.value, enabled: () => enabled.value }); return () => null }
  }))
}
const bodies = () => api.post.mock.calls.map(call => call[1])
beforeEach(() => {
  vi.useFakeTimers()
  api.post.mockReset().mockResolvedValue({ data: {} })
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' })
})
afterEach(() => { wrapper?.unmount(); vi.useRealTimers() })

it('tracks selection, thinking without typing, switches, visibility and pause', async () => {
  open(); await flushPromises()
  expect(bodies()[0]).toMatchObject({ task_id: 'easy', activate: true, sequence: 1 })
  await vi.advanceTimersByTimeAsync(10000)
  expect(bodies().at(-1)).toMatchObject({ task_id: 'easy', activate: false })
  task.value = 'hard'; await flushPromises()
  expect(bodies().at(-1)).toMatchObject({ task_id: 'hard', activate: true })
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' })
  document.dispatchEvent(new Event('visibilitychange')); await flushPromises()
  expect(bodies().at(-1)).toMatchObject({ task_id: null, activate: false })
  const count = bodies().length
  await vi.advanceTimersByTimeAsync(20000)
  expect(bodies()).toHaveLength(count)
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' })
  document.dispatchEvent(new Event('visibilitychange')); await flushPromises()
  expect(bodies().at(-1)).toMatchObject({ task_id: 'hard', activate: true })
  enabled.value = false; await flushPromises()
  expect(bodies().at(-1).task_id).toBeNull()
  expect(bodies().map(b => b.sequence)).toEqual(bodies().map((_, i) => i + 1))
})

it('flushes before submission, tolerates failed tracking and clears on unmount', async () => {
  open(); await flushPromises()
  api.post.mockRejectedValueOnce(new Error('offline'))
  await expect(study.flush()).resolves.toBeUndefined()
  expect(bodies().at(-1)).toMatchObject({ task_id: 'easy', activate: false })
  wrapper.unmount(); await flushPromises(); wrapper = null
  expect(bodies().at(-1).task_id).toBeNull()
  const count = bodies().length
  await vi.advanceTimersByTimeAsync(30000)
  expect(bodies()).toHaveLength(count)
})

it('allows a new selection while an old request is still in flight', async () => {
  let release
  api.post.mockImplementationOnce(() => new Promise(resolve => { release = resolve }))
  open(); await flushPromises()
  task.value = 'hard'; await flushPromises()
  expect(bodies().map(b => b.task_id)).toEqual(['easy', 'hard'])
  expect(bodies()[1].sequence).toBeGreaterThan(bodies()[0].sequence)
  release({ data: {} }); await flushPromises()
})
