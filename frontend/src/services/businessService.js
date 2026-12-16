import { apiClient } from './apiClient'

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

export const businessService = {
  register: (payload) => apiClient.post('/businesses/register', payload).then((r) => r.data),
  async wakeBackend() {
    const apiUrl = new URL(apiClient.defaults.baseURL, window.location.origin)
    apiUrl.pathname = `${apiUrl.pathname.replace(/\/api\/v1\/?$/, '').replace(/\/$/, '')}/health`
    const deadline = Date.now() + 3 * 60 * 1000

    while (Date.now() < deadline) {
      const controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 15000)
      try {
        const response = await fetch(apiUrl, { signal: controller.signal })
        if (response.ok) return response.json()
      } catch { /* The service may still be starting. Retry until the wake-up window ends. */ }
      finally { clearTimeout(timeout) }
      await wait(5000)
    }
    throw new Error('Render is still waking up. Please try the wake button again in a moment.')
  },
}
