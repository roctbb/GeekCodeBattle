import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import Notifications from './CooperativeNotifications.vue'
let wrapper
afterEach(()=>{wrapper?.unmount();vi.useRealTimers()})
it('queues simultaneous solutions and gives each visible notification its own display time',async()=>{
  vi.useFakeTimers()
  let items=Array.from({length:4},(_,i)=>({id:String(i),user_id:'other',name:'Ученик '+i,title:'Задача '+i}))
  wrapper=mount(Notifications,{props:{items,onDismiss:id=>{items=items.filter(item=>item.id!==id);wrapper.setProps({items})}}})
  expect(wrapper.findAll('article')).toHaveLength(3)
  expect(wrapper.text()).not.toContain('Задача 3')
  await vi.advanceTimersByTimeAsync(5000);await flushPromises()
  expect(wrapper.findAll('article')).toHaveLength(1)
  expect(wrapper.text()).toContain('Задача 3')
  await vi.advanceTimersByTimeAsync(4000)
  expect(wrapper.findAll('article')).toHaveLength(1)
  await vi.advanceTimersByTimeAsync(1000);await flushPromises()
  expect(wrapper.findAll('article')).toHaveLength(0)
})
