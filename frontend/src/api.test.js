import { expect, it, vi } from 'vitest'
const mocks = vi.hoisted(() => ({ prove: vi.fn(), wait: vi.fn(send => send()) }))
vi.mock('./guardProof', () => ({ proveInClassroom: mocks.prove, waitForGuardPolicy: mocks.wait }))
import api from './api'

it('retries a challenged operation with the exact body and Guard headers', async () => {
  mocks.prove.mockResolvedValue({ ticket: 'signed', proof_ids: ['one'] })
  const adapter = vi.fn(async config => {
    if (!config.headers['X-Guard-Ticket']) throw { config, response: { status: 428, data: { guard_proof: { ticket: 'signed', items: [] } } } }
    return { status: 200, statusText: 'OK', headers: {}, config, data: { saved: true } }
  })
  const result = await api.post('/rooms/room/submit', { source_code: 'print(42)', language: 'python' }, { adapter })
  expect(result.data.saved).toBe(true)
  expect(adapter).toHaveBeenCalledTimes(2)
  expect(adapter.mock.calls[1][0].data).toBe(adapter.mock.calls[0][0].data)
  expect(adapter.mock.calls[1][0].headers['X-Guard-Proofs']).toBe('one')
})
