import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
const mocks = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn() }))
vi.mock('../../api', () => ({ default: mocks }))
import BattleFairModeSettings from './BattleFairModeSettings.vue'
let wrapper
afterEach(() => { wrapper?.unmount(); vi.clearAllMocks() })

it('loads allowed rooms and saves the teacher selection', async () => {
  mocks.get.mockResolvedValue({ data: { items: [{ id: 'room-a', name: '409' }] } })
  mocks.put.mockResolvedValue({ data: { id: 'battle', fair_mode: true, guard_room_id: 'room-a' } })
  wrapper = mount(BattleFairModeSettings, { props: { battle: { id: 'battle', status: 'draft' } } })
  await wrapper.get('[type=checkbox]').setValue(true)
  await flushPromises()
  await wrapper.get('select').setValue('room-a')
  await wrapper.setProps({ battle: { id: 'battle', status: 'draft' } })
  expect(wrapper.get('[type=checkbox]').element.checked).toBe(true)
  expect(wrapper.get('select').element.value).toBe('room-a')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(mocks.put).toHaveBeenCalledWith('/battles/battle/fair-mode', { fair_mode: true, guard_room_id: 'room-a' })
  expect(wrapper.emitted('saved')[0][0].fair_mode).toBe(true)
})

it('locks configuration during an active battle and reports unavailable Guard', async () => {
  mocks.get.mockRejectedValue({ response: { data: { error: { message: 'Guard недоступен' } } } })
  wrapper = mount(BattleFairModeSettings, { props: { battle: { id: 'battle', status: 'running', fair_mode: true, guard_room_id: 'room-a' } } })
  await flushPromises()
  expect(wrapper.get('[type=checkbox]').element.disabled).toBe(true)
  expect(wrapper.get('[role=alert]').text()).toBe('Guard недоступен')
  expect(wrapper.text()).toContain('после остановки')
})
