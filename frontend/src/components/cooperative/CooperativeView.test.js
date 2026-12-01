import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { defineComponent } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import CooperativeView from './CooperativeView.vue'
import api from '../../api'
vi.mock('../../api',()=>({default:{get:vi.fn(),post:vi.fn()}}))
const Editor=defineComponent({name:'SolutionEditor',props:['modelValue'],emits:['update:modelValue'],template:'<textarea aria-label="Код решения" :value="modelValue" @input="$emit(\'update:modelValue\',$event.target.value)" />'})
const Field=defineComponent({name:'CooperativeField',props:['world','ghost'],emits:['cell'],template:'<div><slot :point="{x:100,y:100}" :width="500" /></div>'})

let wrapper,snapshot
const makeSnapshot=()=>({battle_id:'b',status:'running',room_id:'room',can_play:true,reward:null,
  participants:[{user_id:'u',name:'Саша',damage:0,solved:0}],tasks:[
    {id:'a',title:'Простая',level:1,statement_md:'Сумма',public_tests:[],solved:false},
    {id:'b',title:'Сложная',level:3,statement_md:'Граф',public_tests:[],solved:false}],
  world:{revision:1,time:0,phase:'preparing',wave:0,base_hp:100,duration:1800,ends_at:null,
    cols:22,rows:14,base_cells:[[10,6]],paths:[[[0,1],[1,1]]],towers:[],enemies:[],projectiles:[],effects:[]}})
async function open(props={}){wrapper=mount(CooperativeView,{props:{battle:{id:'b',title:'Колония'},meId:'u',...props},global:{stubs:{CooperativeField:Field,SolutionEditor:Editor,MarkdownText:true,AppIcon:true}}});await flushPromises()}
beforeEach(()=>{localStorage.clear();snapshot=makeSnapshot();api.get.mockImplementation(async url=>({data:url.endsWith('/submissions')?[]:structuredClone(snapshot)}));api.post.mockReset()})
afterEach(()=>wrapper?.unmount())
it('preserves independent task and language drafts while freely switching tasks',async()=>{
  await open();await wrapper.findAll('.coop-task')[0].trigger('click');await flushPromises()
  await wrapper.get('textarea').setValue('print("python")')
  await wrapper.get('.coop-language select').setValue('cpp')
  await wrapper.get('textarea').setValue('int main() {}')
  await wrapper.get('.coop-solve-toolbar select').setValue('b');await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('')
  await wrapper.get('textarea').setValue('# unfinished hard task')
  await wrapper.get('.coop-solve-toolbar select').setValue('a');await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('int main() {}')
  await wrapper.get('.coop-language select').setValue('python')
  expect(wrapper.get('textarea').element.value).toBe('print("python")')
  expect(JSON.parse(localStorage.getItem('gcb:coop-draft:v1:u:b')).drafts.b.python).toContain('unfinished')
})
it('keeps task switching available with a pending tower and opens the picker under a clicked cell',async()=>{
  snapshot.reward={id:'reward',task_id:'a',level:2};await open()
  await wrapper.findAll('.coop-task')[1].trigger('click');await flushPromises()
  await wrapper.get('textarea').setValue('# hard task draft')
  await wrapper.setProps({refreshKey:1});await flushPromises()
  expect(wrapper.get('[role=tabpanel]').attributes('id')).toBe('coop-panel-solve')
  expect(wrapper.get('.send-button').element.disabled).toBe(true)
  await wrapper.get('#coop-game').trigger('click')
  expect(wrapper.find('[role=dialog]').exists()).toBe(false)
  wrapper.findComponent(Field).vm.$emit('cell',{x:3,y:2});await flushPromises()
  expect(wrapper.get('[role=dialog]').text()).toContain('Башня II')
  expect(wrapper.get('[role=dialog]').attributes('style')).toContain('top: 118px')
  await wrapper.findAll('.coop-types button')[2].trigger('click')
  api.post.mockImplementation(async()=>{snapshot.reward=null;snapshot.world.revision=2;snapshot.world.towers=[{id:'reward',owner_id:'u',x:3,y:2,type:'artillery',level:2,damage:0}];return {data:structuredClone(snapshot)}})
  await wrapper.findAll('button').find(b=>b.text()==='Поставить башню').trigger('click');await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/towers',{reward_id:'reward',type:'artillery',x:3,y:2})
  expect(wrapper.find('[role=dialog]').exists()).toBe(false)
  expect(wrapper.findComponent(Field).props('world').towers).toHaveLength(1)
})
it('uses authoritative tower damage for the leaderboard and disables sending after pause',async()=>{
  snapshot.participants.push({user_id:'v',name:'Аня',solved:1})
  snapshot.world.towers=[{id:'t',owner_id:'v',damage:50,x:1,y:2,type:'rapid',level:1}]
  snapshot.status='stopped';snapshot.can_play=false;await open()
  await wrapper.get('#coop-leaders').trigger('click')
  expect(wrapper.findAll('tbody tr')[0].text()).toContain('Аня')
  expect(wrapper.findAll('tbody tr')[0].text()).toContain('50')
  await wrapper.get('#coop-solve').trigger('click');await wrapper.get('textarea').setValue('print(1)')
  expect(wrapper.get('.send-button').element.disabled).toBe(true)
  expect(wrapper.text()).toContain('Матч приостановлен')
})

it('submits the captured task and draft when switching during a tracking flush',async()=>{
  await open();await wrapper.findAll('.coop-task')[0].trigger('click');await flushPromises()
  await wrapper.get('textarea').setValue('print("easy")')
  let release
  api.post.mockImplementationOnce(()=>new Promise(resolve=>{release=resolve})).mockResolvedValue({data:{}})
  await wrapper.get('.send-button').trigger('click');await flushPromises()
  await wrapper.get('.coop-solve-toolbar select').setValue('b');await flushPromises()
  await wrapper.get('textarea').setValue('# still working on hard')
  release({data:{}});await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/tasks/a/submit',{language:'python',source_code:'print("easy")'})
})

it('opens a past submission from the pipeline without changing the current draft',async()=>{
  const attempt={id:'sub',created_at:'2026-11-30T12:00:00Z',language:'python',source_code:'print("old")',verdict:'wrong_answer',tests_passed:0,tests_total:1,tests:[{number:1,hidden:false,passed:false,input:'1',expected:'2',actual:'3'}]}
  localStorage.setItem('gcb:coop-draft:v1:u:b',JSON.stringify({drafts:{a:{python:'print("working")'}},languages:{}}))
  api.get.mockImplementation(async url=>({data:url.endsWith('/submissions')?[attempt]:structuredClone(snapshot)}))
  await open();await wrapper.findAll('.coop-task')[0].trigger('click');await flushPromises()
  expect(wrapper.find('dialog').exists()).toBe(false)
  await wrapper.get('[aria-label="Отправка 1: Есть ошибки"]').trigger('click');await flushPromises()
  expect(wrapper.get('dialog').text()).toContain('Отчёт о посылке')
  expect(wrapper.get('dialog').text()).toContain('Не пройден')
  expect(wrapper.get('textarea').element.value).toBe('print("working")')
  await wrapper.get('[aria-label="Закрыть отчёт"]').trigger('click')
  expect(wrapper.find('dialog').exists()).toBe(false)
})

it('hides the language selector and uses the fixed task language over a saved preference',async()=>{
  snapshot.tasks[0].languages=['cpp']
  localStorage.setItem('gcb:coop-draft:v1:u:b',JSON.stringify({drafts:{a:{python:'print(2)',cpp:'int main() {}'}},languages:{a:'python'}}))
  await open();await wrapper.findAll('.coop-task')[0].trigger('click');await flushPromises()
  expect(wrapper.find('.coop-language select').exists()).toBe(false)
  expect(wrapper.get('.coop-language').text()).toContain('C++17')
  expect(wrapper.get('textarea').element.value).toBe('int main() {}')
  expect(wrapper.find('.custom-test-toggle').exists()).toBe(false)
})


it('shows who solved each task without marking another player’s task as mine',async()=>{
  snapshot.tasks[0].solved_by=[{user_id:'v',name:'Аня'}]
  await open()
  const task=wrapper.findAll('.coop-task')[0]
  expect(task.get('.coop-solvers').attributes('title')).toBe('Аня')
  expect(task.get('.coop-solvers').attributes('aria-label')).toBe('Решили: Аня')
  expect(task.text()).not.toContain('Аня')
  expect(task.classes()).not.toContain('solved')
  await task.trigger('click');await flushPromises()
  await wrapper.get('textarea').setValue('print(1)')
  expect(wrapper.get('.send-button').element.disabled).toBe(false)
})

it('keeps submission available after defeat even with an unplaced tower',async()=>{
  snapshot.status='finished';snapshot.can_play=false;snapshot.can_submit=true
  snapshot.reward={id:'reward',task_id:'b',level:3}
  snapshot.world.phase='lost';snapshot.world.base_hp=0
  await open();await wrapper.findAll('.coop-task')[0].trigger('click');await flushPromises()
  await wrapper.get('textarea').setValue('print(1)')
  expect(wrapper.get('.send-button').element.disabled).toBe(false)
  expect(wrapper.findComponent(Field).exists()).toBe(false)
  snapshot.tasks[0].accepted_after_finish=true
  await wrapper.setProps({refreshKey:1});await flushPromises()
  expect(wrapper.get('.send-button').element.disabled).toBe(true)
})

it('lets the teacher revive a defeated colony and change both timers',async()=>{
  snapshot.status='finished';snapshot.can_play=false;snapshot.world.phase='lost';snapshot.world.base_hp=0
  await open({teacher:true})
  api.post.mockImplementation(async(url)=>{
    if(url.endsWith('/base/restore')){snapshot.status='stopped';snapshot.world.phase='wave';snapshot.world.base_hp=100;snapshot.world.revision++}
    return {data:structuredClone(snapshot)}
  })
  await wrapper.findAll('button').find(b=>b.text()==='Оживить базу').trigger('click');await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/base/restore',{})
  expect(wrapper.text()).toContain('100 / 100')
  snapshot.status='running';snapshot.world.phase='preparing';snapshot.world.started_at=null
  snapshot.world.wave_pause_seconds=60;snapshot.world.preparation_seconds=180;snapshot.world.next_wave_lanes=[0]
  await wrapper.setProps({refreshKey:1});await flushPromises()
  expect(wrapper.get('.coop-wave').text()).toContain('Слева')
  const prep=wrapper.get('input[aria-label="Время подготовки до первой волны в секундах"]')
  await prep.setValue('300');await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/waves/timing',{preparation_seconds:300})
  const pause=wrapper.get('input[aria-label="Перерыв между волнами в секундах"]')
  await pause.setValue('120');await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/waves/timing',{pause_seconds:120})
  expect(pause.attributes('max')).toBe('600')
  await pause.setValue('480');await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/waves/timing',{pause_seconds:480})
  const difficulty=wrapper.get('input[aria-label="Сила следующей волны в процентах"]')
  await difficulty.setValue('200');await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/battles/b/cooperative/waves/difficulty',{percent:200})
  expect(wrapper.find('[role=tablist]').exists()).toBe(false)
  await wrapper.setProps({view:'leaders'});await flushPromises()
  expect(wrapper.find('.coop-leaderboard').exists()).toBe(true)
  await wrapper.setProps({view:'game'});await flushPromises()
  expect(wrapper.findComponent(Field).exists()).toBe(true)
})


it('seeds each task and language from its starter and preserves an explicitly empty draft',async()=>{
  snapshot.tasks[0].starter_code={python:'# TODO python',cpp:'// TODO cpp'}
  snapshot.tasks[1].starter_code={python:'# TODO hard'}
  await open();await wrapper.findAll('.coop-task')[0].trigger('click');await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('# TODO python')
  await wrapper.get('textarea').setValue('my solution')
  await wrapper.get('.coop-language select').setValue('cpp')
  expect(wrapper.get('textarea').element.value).toBe('// TODO cpp')
  await wrapper.get('.coop-language select').setValue('python')
  expect(wrapper.get('textarea').element.value).toBe('my solution')
  await wrapper.get('.coop-solve-toolbar select').setValue('b');await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('# TODO hard')
  await wrapper.get('textarea').setValue('')
  await wrapper.setProps({refreshKey:3});await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('')
})
