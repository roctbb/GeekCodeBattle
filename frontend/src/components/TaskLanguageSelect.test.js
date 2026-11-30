import { expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import TaskLanguageSelect from './TaskLanguageSelect.vue'

it('shows a fixed language as text and switches away from an incompatible saved choice',()=>{
  const wrapper=mount(TaskLanguageSelect,{props:{modelValue:'python',languages:['cpp']}})
  expect(wrapper.find('select').exists()).toBe(false)
  expect(wrapper.text()).toBe('C++17')
  expect(wrapper.emitted('update:modelValue')).toEqual([['cpp']])
  wrapper.unmount()
})

it('retains the selector when multiple languages are allowed',async()=>{
  const wrapper=mount(TaskLanguageSelect,{props:{modelValue:'python',languages:['python','cpp']}})
  expect(wrapper.findAll('option')).toHaveLength(2)
  await wrapper.get('select').setValue('cpp')
  expect(wrapper.emitted('update:modelValue')).toEqual([['cpp']])
  wrapper.unmount()
})
