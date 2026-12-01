import axios from 'axios'
import { proveInClassroom, waitForGuardPolicy } from './guardProof'
import { withGuardProgress } from './composables/useGuardProgress'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
  withCredentials: true
})

// Cache payloads in this tab only; the server rechecks authorization on every GET.
const snapshots = new Map()
const snapshotKey = config => JSON.stringify([config.baseURL, config.url, config.params || {}])
api.interceptors.request.use(config => {
  if (config.url?.includes('logout') || config.url?.includes('/auth/')) snapshots.clear()
  if (config.method === 'get') {
    const cached = snapshots.get(snapshotKey(config))
    if (cached) config.headers['If-None-Match'] = cached.etag
    config.validateStatus = status => (status >= 200 && status < 300) || status === 304
  }
  return config
})
api.interceptors.response.use(response => {
  const key = snapshotKey(response.config)
  if (response.status === 304) {
    const cached = snapshots.get(key)
    if (!cached) throw Error('Missing local snapshot')
    return { ...response, status: 200, data: structuredClone(cached.data) }
  }
  const etag = response.headers?.etag
  if (response.config.method === 'get' && etag && response.data && typeof response.data === 'object' && !(response.data instanceof Blob)) {
    if (snapshots.size >= 24) snapshots.delete(snapshots.keys().next().value)
    snapshots.set(key, { etag, data: structuredClone(response.data) })
  }
  return response
}, error => { if (error.response?.status === 401 || error.response?.status === 403) snapshots.clear(); return Promise.reject(error) })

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
