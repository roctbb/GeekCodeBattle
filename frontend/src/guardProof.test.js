import { afterEach, expect, it, vi } from 'vitest'
import { proveInClassroom, waitForGuardPolicy } from './guardProof'

afterEach(() => vi.useRealTimers())
const challenge = { ticket: 'ticket', items: [{ id: 'proof', token: 'opaque', url: 'https://lan.example/v1/browser-proof' }] }

it('sends only the opaque token to the LAN endpoint without cookies', async () => {
  const fetchLocal = vi.fn().mockResolvedValue({ ok: true })
  expect(await proveInClassroom(challenge, fetchLocal)).toEqual({ ticket: 'ticket', proof_ids: ['proof'] })
  const [url, options] = fetchLocal.mock.calls[0]
  expect(url).toBe(challenge.items[0].url)
  expect(JSON.parse(options.body)).toEqual({ token: 'opaque' })
  expect(options).toMatchObject({ credentials: 'omit', redirect: 'error', cache: 'no-store', referrerPolicy: 'no-referrer' })
})

it('refuses unsafe endpoints and preserves candidates when a LAN reply is lost', async () => {
  const fetchLocal = vi.fn().mockRejectedValue(Error('offline'))
  await expect(proveInClassroom({ ...challenge, items: [{ ...challenge.items[0], url: 'http://lan.example/v1/browser-proof' }] }, fetchLocal)).rejects.toThrow()
  expect(fetchLocal).not.toHaveBeenCalled()
  expect((await proveInClassroom(challenge, fetchLocal)).proof_ids).toEqual(['proof'])
})

it('retries only policy-pending rejections, without replaying failed operations', async () => {
  vi.useFakeTimers()
  const pending = { response: { data: { error: { code: 'guard_restriction_pending' } } } }
  const send = vi.fn().mockRejectedValueOnce(pending).mockResolvedValue('saved')
  const result = waitForGuardPolicy(send)
  await vi.advanceTimersByTimeAsync(1500)
  expect(await result).toBe('saved')
  expect(send).toHaveBeenCalledTimes(2)
  const timeout = Error('HTTP timeout')
  const unsafe = vi.fn().mockRejectedValue(timeout)
  await expect(waitForGuardPolicy(unsafe)).rejects.toBe(timeout)
  expect(unsafe).toHaveBeenCalledTimes(1)
})

it('returns the confirmed router without waiting for an unreachable peer', async () => {
  const slow = { id: 'unreachable', token: 'opaque', url: 'https://slow.example/v1/browser-proof' }
  const result = await proveInClassroom({ ...challenge, items: [challenge.items[0], slow] }, async url => {
    if (url.includes('slow.example')) return new Promise(() => {})
    return { ok: true }
  })
  expect(result.proof_ids).toEqual(['proof'])
})
