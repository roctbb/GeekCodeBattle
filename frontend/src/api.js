import axios from 'axios'
import { proveInClassroom, waitForGuardPolicy } from './guardProof'
import { withGuardProgress } from './composables/useGuardProgress'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
  withCredentials: true
})

api.interceptors.response.use(response => response, async error => {
  if (error.response?.status === 428 && error.response.data?.guard_proof && !error.config.headers['X-Guard-Ticket']) {
    const proof = await withGuardProgress('lan', () => proveInClassroom(error.response.data.guard_proof))
    error.config.headers['X-Guard-Ticket'] = proof.ticket
    error.config.headers['X-Guard-Proofs'] = proof.proof_ids.join(',')
    return withGuardProgress('policy', () => waitForGuardPolicy(() => api.request(error.config)))
  }
  return Promise.reject(error)
})

export default api
