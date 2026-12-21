import { apiClient, USE_MOCK } from './apiClient'

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Render Free sleeps after ~15 min idle, so treat the server as awake for 10 min after a successful ping.
const AWAKE_TTL_MS = 10 * 60 * 1000
let awakeAt = 0

export const businessService = {
  register: (payload) => apiClient.post('/businesses/register', payload).then((r) => r.data),
  isBackendAwake: () => USE_MOCK || Date.now() - awakeAt < AWAKE_TTL_MS,
  async wakeBackend(signal) {
    if (USE_MOCK) return null  // mock mode has no real server to wake
    const apiUrl = new URL(apiClient.defaults.baseURL, window.location.origin)
    apiUrl.pathname = `${apiUrl.pathname.replace(/\/api\/v1\/?$/, '').replace(/\/$/, '')}/health`
    const deadline = Date.now() + 3 * 60 * 1000

    while (Date.now() < deadline) {
      if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')
      const controller = new AbortController()
      const onAbort = () => controller.abort()
      signal?.addEventListener('abort', onAbort, { once: true })
      const timeout = setTimeout(() => controller.abort(), 15000)
      try {
        const response = await fetch(apiUrl, { signal: controller.signal })
        if (response.ok) { awakeAt = Date.now(); return await response.json() }
      } catch { /* The service may still be starting. Retry until the wake-up window ends. */ }
      finally { clearTimeout(timeout); signal?.removeEventListener('abort', onAbort) }
      if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')
      await wait(5000)
    }
    throw new Error('Render is still waking up. Please try again in a moment.')
  },
}
