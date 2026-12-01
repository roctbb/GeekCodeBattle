// The LAN endpoint receives only a one-use token, without cookies or user IDs.
export async function proveInClassroom({ ticket, items }, fetchLocal = fetch) {
  if (!Array.isArray(items) || items.length < 1 || items.length > 4) throw Error('Invalid Guard proof')
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 10000)
  try {
    const pending = items.map(async item => {
      const url = new URL(item.url)
      if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/v1/browser-proof' || url.search || url.hash) throw Error('Invalid Guard endpoint')
      try {
        const response = await fetchLocal(url.href, {
          method: 'POST', mode: 'cors', credentials: 'omit', cache: 'no-store', redirect: 'error',
          referrerPolicy: 'no-referrer', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: item.token, ...(item.challenge ? { challenge: item.challenge } : {}) }), signal: controller.signal,
        })
        return { id: item.id, confirmed: response.ok }
      } catch { return { id: item.id, confirmed: false } }
    })
    // A confirmed router is enough. If every reply is lost, retain all handles
    // so Guard can recover the completed proof from its authoritative state.
    const results = await Promise.race([
      Promise.any(pending.map(value => value.then(result => result.confirmed ? result : Promise.reject(Error('unconfirmed'))))).then(result => [result]).catch(() => Promise.all(pending)),
      Promise.all(pending),
    ])
    results.sort((a, b) => Number(b.confirmed) - Number(a.confirmed))
    return { ticket, proof_ids: results.map(item => item.id) }
  } finally {
    controller.abort()
    clearTimeout(timeout)
  }
}

export async function waitForGuardPolicy(send) {
  const deadline = Date.now() + 30000
  while (true) {
    try { return await send() } catch (error) {
      // This explicit rejection happens before the operation or proof is consumed.
      if (error.response?.data?.error?.code !== 'guard_restriction_pending' || Date.now() >= deadline) throw error
      await new Promise(resolve => setTimeout(resolve, 1500))
    }
  }
}
