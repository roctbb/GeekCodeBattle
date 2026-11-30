import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import StudentActiveRoomView from './StudentActiveRoomView.vue'
const api = vi.hoisted(() => ({ post: vi.fn(), get: vi.fn() }))
vi.mock('../../api', () => ({ default: api }))
let wrapper
const props = {
  roomId: 'room',
  meId: 'me',
  submitCode: 'print(3)',
  submitLanguage: 'python',
  task: {
    title: 'A+B',
    statement_md: 'Сложите числа',
    public_tests: [{ input: '1 2', expected: '3' }],
  },
}
const global = {
  stubs: {
    SolutionEditor: { name: 'SolutionEditor', props: ['diagnostics'], template: '<textarea aria-label="Код решения" />' },
    RouterLink: { template: '<a><slot /></a>' },
  },
}
afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
  vi.clearAllMocks()
  localStorage.clear()
})

it.each([
  ['compilation_error', 'Ошибка компиляции'],
  ['runtime_error', 'Ошибка времени выполнения'],
  ['time_limit_exceeded', 'Превышен лимит времени'],
  ['output_limit_exceeded', 'Превышен лимит вывода'],
])('shows %s and the count of all tests when submitting', async (verdict, label) => {
  wrapper = mount(StudentActiveRoomView, { props: { ...props, mySubmission: {
    id: 'sub', verdict, tests_passed: 2, tests_total: 7, source_code: props.submitCode, language: 'python',
  } }, global })
  await wrapper.get('.send-button').trigger('click')
  expect(wrapper.emitted('submit')).toHaveLength(1)
  expect(wrapper.find('.run-button').exists()).toBe(false)
  await wrapper.get('.submission-pipeline button').trigger('click')
  expect(wrapper.get('dialog').text()).toContain(label)
  expect(wrapper.get('dialog').text()).toContain('2 из 7 тестов пройдено')
})

it('does not invent a zero count for pending or unknown results', async () => {
  wrapper = mount(StudentActiveRoomView, { props: { ...props, mySubmission: {
    id: 'sub', verdict: 'queued', tests_passed: null, tests_total: null,
  } }, global })
  await wrapper.get('.submission-pipeline button').trigger('click')
  expect(wrapper.text()).toContain('Проверяется')
  expect(wrapper.find('.submission-test-count').exists()).toBe(false)
})

it('offers only submission on all tests and keeps examples read-only',async()=>{
  wrapper=mount(StudentActiveRoomView,{props,global})
  expect(wrapper.find('.custom-test-toggle').exists()).toBe(false)
  expect(wrapper.find('.run-button').exists()).toBe(false)
  expect(wrapper.find('.example-row button').exists()).toBe(false)
  wrapper.findComponent({name:'SolutionEditor'}).vm.$emit('run')
  await flushPromises()
  expect(wrapper.emitted('submit')).toHaveLength(1)
  expect(api.post).not.toHaveBeenCalled()
})

it('keeps the task and editor locked throughout the server countdown', async () => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date('2026-10-17T12:00:00Z'))
  wrapper = mount(StudentActiveRoomView, {
    props: {
      ...props,
      task: null,
      effectsEnabled: false,
      round: {
        is_preparing: true,
        server_now: '2026-10-17T12:00:00Z',
        started_at: '2026-10-17T12:00:03Z',
      },
    },
    global,
  })
  expect(wrapper.find('.arena-solution').exists()).toBe(false)
  expect(wrapper.get('.match-countdown').text()).toBe('3')
  expect(wrapper.get('.match-countdown').classes()).not.toContain('animated')
  await vi.advanceTimersByTimeAsync(3000)
  expect(wrapper.emitted('round-start')).toHaveLength(1)
  expect(wrapper.find('.arena-solution').exists()).toBe(false)
  // A request may arrive a few milliseconds early or fail. Retry without
  // exposing the editor until the server actually releases the task.
  await vi.advanceTimersByTimeAsync(1000)
  expect(wrapper.emitted('round-start')).toHaveLength(2)
  expect(wrapper.find('.arena-solution').exists()).toBe(false)
  await wrapper.setProps({ round: { is_preparing: false }, task: props.task })
  expect(wrapper.find('.arena-solution').exists()).toBe(true)
  await vi.advanceTimersByTimeAsync(6000)
  expect(wrapper.emitted('round-start')).toHaveLength(2)
})

it('binds official diagnostics to the source and clears them after editing or a newer successful submission', async () => {
  const code = 'x = 1\nprint(x / 0)'
  wrapper = mount(StudentActiveRoomView, { props: { ...props, submitCode: code, mySubmission: {
    id: 'sub', language: 'python', source_code: code, created_at: '2026-10-17T12:00:00Z', verdict: 'internal_error',
    checker_message: 'File "main.py", line 2\nZeroDivisionError: division by zero',
  } }, global })
  const editor = wrapper.findComponent({ name: 'SolutionEditor' })
  expect(editor.props('diagnostics').items[0].line).toBe(2)
  await wrapper.setProps({ submitCode: code + '\nprint(3)' })
  expect(editor.props('diagnostics')).toBeNull()
  await wrapper.setProps({ submitCode: code })
  await wrapper.setProps({mySubmission:{id:'new',language:'python',source_code:code,created_at:'2026-10-17T12:01:00Z',verdict:'accepted'}})
  expect(editor.props('diagnostics').items).toEqual([])
  expect(wrapper.find('.code-diff').exists()).toBe(false)
})

it('uses a compact fullscreen layout without recreating the editor and restores page scrolling', async () => {
  wrapper = mount(StudentActiveRoomView, { props, global })
  const editor = wrapper.findComponent({ name: 'SolutionEditor' }).vm
  const original = document.body.style.overflow
  await wrapper.findAll('button').find(button => button.text() === 'На весь экран').trigger('click')
  expect(wrapper.get('.arena').classes()).toContain('is-fullscreen')
  expect(wrapper.get('.arena-workspace').classes()).not.toContain('is-split')
  expect(document.body.style.overflow).toBe('hidden')
  await wrapper.get('.focus-controls button').trigger('click')
  expect(wrapper.get('.arena-workspace').classes()).toContain('show-task')
  expect(wrapper.findComponent({ name: 'SolutionEditor' }).vm).toBe(editor)
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
  await flushPromises()
  expect(wrapper.get('.arena').classes()).not.toContain('is-fullscreen')
  expect(document.body.style.overflow).toBe(original)
  expect(wrapper.find('.run-button').exists()).toBe(false)
  expect(wrapper.get('.send-button').attributes('aria-keyshortcuts')).toContain('+Shift+Enter')
})

it('counts elapsed time and unlocks surrender after ten server minutes without reloading', async () => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date('2026-10-17T09:00:00Z'))
  wrapper = mount(StudentActiveRoomView, { props: { ...props, round: {
    is_active: true, started_at: '2026-10-17T12:00:00Z', server_now: '2026-10-17T12:09:59Z',
    surrender_available_at: '2026-10-17T12:10:00Z', can_surrender: false,
  } }, global })
  expect(wrapper.get('.arena-clock').text()).toContain('Время решения09:59')
  expect(wrapper.get('.surrender-button').text()).toBe('Сдаться через 00:01')
  expect(wrapper.get('.surrender-button').attributes('disabled')).toBeDefined()
  await vi.advanceTimersByTimeAsync(1000)
  expect(wrapper.get('.arena-clock strong').text()).toBe('10:00')
  expect(wrapper.get('.surrender-button').attributes('disabled')).toBeUndefined()
  await wrapper.get('.surrender-button').trigger('click')
  expect(wrapper.emitted('surrender')).toHaveLength(1)
  await wrapper.setProps({ canSubmit: false })
  expect(wrapper.get('.surrender-button').attributes('disabled')).toBeDefined()
  expect(wrapper.text()).not.toContain('До конца раунда')
})

it('unlocks surrender immediately when the opponent solves before ten minutes', async () => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date('2026-10-23T12:01:00Z'))
  wrapper = mount(StudentActiveRoomView, { props: { ...props, round: {
    is_active: true, started_at: '2026-10-23T12:00:00Z', server_now: '2026-10-23T12:01:00Z',
    surrender_available_at: '2026-10-23T12:10:00Z', can_surrender: false,
  }, participants: [{ student_id: 'me' }, { student_id: 'opponent' }] }, global })
  expect(wrapper.get('.surrender-button').attributes('disabled')).toBeDefined()
  await wrapper.setProps({ participants: [{ student_id: 'me' }, { student_id: 'opponent', accepted_at: '2026-10-23T12:00:59Z' }] })
  expect(wrapper.get('.surrender-button').text()).toBe('Сдаться')
  expect(wrapper.get('.surrender-button').attributes('disabled')).toBeUndefined()
  await wrapper.get('.surrender-button').trigger('click')
  expect(wrapper.emitted('surrender')).toHaveLength(1)
})

it('shows surrender and the solve bonus while keeping the editor available', async () => {
  wrapper = mount(StudentActiveRoomView, { props: { ...props, participants: [
    { student_id: 'me', name: 'Я' }, { student_id: 'other', name: 'Соперник', surrendered_at: '2026-10-17T12:10:00Z' },
  ], round: { surrender_solve_bonus: 20 } }, global })
  expect(wrapper.get('.round-notice').text()).toContain('+20 очков')
  expect(wrapper.get('.round-notice').text()).toContain('Время не ограничено')
  expect(wrapper.findAll('.arena-player')[1].text()).toContain('Сдался')
  expect(wrapper.find('.arena-solution').exists()).toBe(true)
  await wrapper.findAll('button').find(button => button.text() === 'На весь экран').trigger('click')
  expect(wrapper.get('.round-notice').exists()).toBe(true)
})
