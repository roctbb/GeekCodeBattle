// The LAN endpoint receives only a one-use token, without cookies or user IDs.
export async function proveInClassroom({ ticket, items }, fetchLocal = fetch) {
  if (!Array.isArray(items) || items.length < 1 || items.length > 4) throw Error('Invalid Guard proof')
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 10000)
  try {
    const results = await Promise.all(items.map(async item => {
      const url = new URL(item.url)
      if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/v1/browser-proof' || url.search || url.hash) {
        throw Error('Invalid Guard endpoint')
      }
      let confirmed = false
      try {
        const response = await fetchLocal(url.href, {
          method: 'POST', mode: 'cors', credentials: 'omit', cache: 'no-store', redirect: 'error',
          referrerPolicy: 'no-referrer', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: item.token }), signal: controller.signal,
        })
        confirmed = response.ok
      } catch { /* The agent may have proved the request even if its response was lost. */ }
      return { id: item.id, confirmed }
    }))
    results.sort((a, b) => Number(b.confirmed) - Number(a.confirmed))
    return { ticket, proof_ids: results.map(item => item.id) }
  } finally {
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
