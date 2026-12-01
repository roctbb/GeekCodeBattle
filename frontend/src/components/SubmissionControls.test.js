import { afterEach, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import SubmissionControls from './SubmissionControls.vue'
vi.mock('../api',()=>({default:{get:vi.fn()}}))
let wrapper
afterEach(()=>wrapper?.unmount())
const props={roomId:'room',taskId:'task',code:'print(2)',language:'python'}

it('shows actual Executor phases and completed test counts while pending',async()=>{
  wrapper=mount(SubmissionControls,{props:{...props,submission:{id:'s',verdict:'queued',execution_progress:{phase:'compiling',sequence:1}}}})
  expect(wrapper.text()).toContain('Компиляция')
  await wrapper.setProps({submission:{id:'s',verdict:'queued',execution_progress:{phase:'testing',sequence:2,completed:3,total:8}}})
  expect(wrapper.text()).toContain('Проверка тестов')
  expect(wrapper.get('progress').attributes('value')).toBe('3')
  expect(wrapper.get('progress').attributes('max')).toBe('8')
})

it('opens per-test results without exposing hidden data',async()=>{
  wrapper=mount(SubmissionControls,{props:{...props,submission:{id:'s',verdict:'wrong_answer',language:'python',source_code:'print(2)',tests_passed:1,tests_total:2,tests:[
    {number:1,hidden:false,passed:false,input:'1',expected:'2',actual:'3'},
    {number:2,hidden:true,passed:true,input:'SECRET_INPUT',expected:'SECRET_EXPECTED',actual:'SECRET_OUTPUT',error:'SECRET_ERROR'}]}}})
  expect(wrapper.find('dialog').exists()).toBe(false)
  await wrapper.get('.submission-pipeline button').trigger('click')
  expect(wrapper.text()).toContain('1 из 2')
  expect(wrapper.text()).toContain('× Не пройден')
  expect(wrapper.text()).toContain('✓ Пройден')
  expect(wrapper.text()).toContain('Ожидалось')
  expect(wrapper.text()).toContain('Получено')
  expect(wrapper.text()).not.toContain('SECRET')
  expect(wrapper.findAll('.report-control button')).toHaveLength(1)
})

it('offers only a full submission and blocks it while checking, offline or empty',async()=>{
  wrapper=mount(SubmissionControls,{props})
  expect(wrapper.findAll('button')).toHaveLength(1)
  expect(wrapper.text()).not.toContain('Свой тест')
  expect(wrapper.text()).not.toContain('Проверить примеры')
  wrapper.vm.send()
  expect(wrapper.emitted('submit')).toHaveLength(1)
  for(const state of [{isChecking:true},{isChecking:false,canSubmit:false},{canSubmit:true,code:' '}]){
    await wrapper.setProps(state)
    expect(wrapper.get('.send-button').element.disabled).toBe(true)
    wrapper.vm.send()
  }
  expect(wrapper.emitted('submit')).toHaveLength(1)
})

it('shows skipped tests without marking them failed or revealing hidden fixtures',async()=>{
  wrapper=mount(SubmissionControls,{props:{...props,submission:{id:'s',verdict:'wrong_answer',source_code:'print(2)',tests_passed:0,tests_total:2,tests:[
    {number:1,hidden:false,passed:false,input:'1',expected:'2',actual:'3'},
    {number:2,hidden:true,passed:null,verdict:'skipped',input:'SECRET_INPUT'}]}}})
  await wrapper.get('.submission-pipeline button').trigger('click')
  expect(wrapper.text()).toContain('Не проверялось')
  expect(wrapper.text()).not.toContain('SECRET')
  expect(wrapper.findAll('.report-fail')).toHaveLength(1)
})
