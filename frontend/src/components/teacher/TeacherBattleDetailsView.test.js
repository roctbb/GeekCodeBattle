import { afterEach, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import TeacherBattleDetailsView from './TeacherBattleDetailsView.vue'
let wrapper
const battle = { id:'battle', title:'Алгоритмы', status:'running', invite_code:'CPP8' }
const global = { stubs:{ TeacherBattleStatistics:true, BattleInviteSettings:true } }
afterEach(() => wrapper?.unmount())
it('shows one main action and merges the live queue with admitted participants', async () => {
  wrapper = mount(TeacherBattleDetailsView, { global, props:{ selectedBattle:battle, battleTasks:[{ id:'task' }], queueEntries:[{ user_id:'one', name:'Анна', status:'fighting', is_online:true }], leaderboardParticipants:[{ user_id:'one', name:'Анна', battle_points:140 }, { user_id:'two', name:'Борис', battle_points:30 }] } })
  expect(wrapper.findAll('tbody tr')).toHaveLength(2)
  expect(wrapper.text()).toContain('Борис')
  expect(wrapper.text()).toContain('140')
  expect(wrapper.find('battle-invite-settings-stub').exists()).toBe(false)
  expect(wrapper.text()).not.toContain('Завершить батл')
  await wrapper.get('.main-battle-action').trigger('click')
  expect(wrapper.emitted('stop')).toHaveLength(1)
  await wrapper.get('#battle-tab-settings').trigger('click')
  expect(wrapper.emitted('update:section').at(-1)).toEqual(['settings'])
  await wrapper.setProps({ section:'settings' })
  expect(wrapper.find('battle-invite-settings-stub').exists()).toBe(true)
})
it('filters rooms by state and participant, preserving journal access', async () => {
  const rooms = [{ room_id:'active', status:'active', latest_match:{ task:{ title:'Сумма' }, participants:[{ student:{ name:'Анна' } }] } }, { room_id:'past', status:'finished', latest_match:{ task:{ title:'Цикл' }, participants:[{ student:{ name:'Борис' } }] } }]
  wrapper = mount(TeacherBattleDetailsView, { global, props:{ selectedBattle:battle, section:'rooms', battleLogs:rooms } })
  expect(wrapper.text()).toContain('Анна')
  expect(wrapper.text()).not.toContain('Борис')
  await wrapper.findAll('button').find(b => b.text() === 'Завершённые').trigger('click')
  await wrapper.get('[aria-label="Разделы батла"] button').trigger('keydown', { key:'End' })
  expect(wrapper.emitted('update:section').at(-1)).toEqual(['settings'])
  await wrapper.get('.rooms-table button').trigger('click')
  expect(wrapper.emitted('open-room-log').at(-1)).toEqual(['past'])
  await wrapper.get('[placeholder="Участник или задача"]').setValue('Анна')
  expect(wrapper.find('.rooms-table').exists()).toBe(false)
})

it('uses the shared field instead of duel rooms for cooperative battles, including old room links', () => {
  wrapper = mount(TeacherBattleDetailsView, { global, props:{ selectedBattle:{ ...battle, mode:'cooperative' }, section:'rooms' } })
  expect(wrapper.findAll('[role=tab]').map(tab => tab.text())).toEqual(['Обзор', 'Общее поле', 'Лидерборд', 'Настройки'])
  expect(wrapper.get('[role=tabpanel]').attributes('id')).toBe('battle-panel-overview')
  expect(wrapper.find('.rooms-table').exists()).toBe(false)
})

it('shows cooperative presence and tower damage, including a player who left', () => {
  wrapper = mount(TeacherBattleDetailsView, { global, props:{ selectedBattle:{ ...battle, mode:'cooperative' },
    queueEntries:[{ user_id:'one', name:'Анна', status:'playing', is_online:true }],
    leaderboardParticipants:[{ user_id:'one', name:'Анна', season_points:140 }, { user_id:'two', name:'Борис', season_points:30, is_online:true }] } })
  expect(wrapper.text()).toContain('Урон башен')
  expect(wrapper.text()).not.toContain('Готовы к раунду')
  expect(wrapper.text()).not.toContain('Очки')
  expect(wrapper.findAll('tbody tr')[1].text()).toContain('Не в лобби')
  expect(wrapper.findAll('tbody tr')[1].find('.presence-dot').classes()).toContain('offline')
})


it('uses a single teacher navigation row and opens the cooperative leaderboard from it', async () => {
  wrapper = mount(TeacherBattleDetailsView, { global:{stubs:{CooperativeView:true}},
    props:{ selectedBattle:{...battle,mode:'cooperative'},section:'leaders' } })
  expect(wrapper.findAll('[role=tablist]')).toHaveLength(1)
  expect(wrapper.findComponent({name:'CooperativeView'}).props('view')).toBe('leaders')
  await wrapper.setProps({section:'game'})
  expect(wrapper.findComponent({name:'CooperativeView'}).props('view')).toBe('game')
})

it('redirects old cooperative pupil tabs to the leaderboard and forwards pupil links',async()=>{
  wrapper=mount(TeacherBattleDetailsView,{global:{stubs:{CooperativeView:true}},props:{selectedBattle:{...battle,mode:'cooperative'},section:'students'}})
  expect(wrapper.find('#battle-tab-students').exists()).toBe(false)
  const coop=wrapper.findComponent({name:'CooperativeView'})
  expect(coop.props('view')).toBe('leaders')
  coop.vm.$emit('open-student',{studentId:'one'})
  expect(wrapper.emitted('open-student')).toEqual([[{studentId:'one'}]])
})
