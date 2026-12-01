import { expect, it } from 'vitest'
import { guardProgress, withGuardProgress } from './useGuardProgress'

it('keeps Guard progress visible until all concurrent proofs settle and clears failures', async () => {
  let finishLan, finishPolicy
  const lan = withGuardProgress('lan', () => new Promise(resolve => { finishLan = resolve }))
  expect(guardProgress.value).toBe('Проверяем подключение к сети exam…')
  const policy = withGuardProgress('policy', () => new Promise(resolve => { finishPolicy = resolve }))
  expect(guardProgress.value).toBe('Guard применяет ограничение интернета…')
  finishPolicy(); await policy
  expect(guardProgress.value).toBe('Проверяем подключение к сети exam…')
  finishLan(); await lan
  expect(guardProgress.value).toBe('')
  await expect(withGuardProgress('lan', async () => { throw Error('offline') })).rejects.toThrow('offline')
  expect(guardProgress.value).toBe('')
})
