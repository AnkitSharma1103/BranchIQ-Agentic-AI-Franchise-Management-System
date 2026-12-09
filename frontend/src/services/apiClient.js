import axios from 'axios'
import { handlers } from '../mocks/handlers'

<<<<<<< HEAD
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'  // real API unless mock mode is explicitly requested
=======
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false'
>>>>>>> origin/main

// Mock adapter: resolves requests from src/mocks/handlers.js. Disabled when VITE_USE_MOCK=false.
const mockAdapter = async (config) => {
  const method = config.method.toUpperCase()
  const path = config.url.replace(config.baseURL ?? '', '').split('?')[0]
  const respond = (status, data) => ({ data, status, statusText: String(status), headers: {}, config })
  let handler, params = {}
  for (const [key, h] of Object.entries(handlers)) {
    const [m, pattern] = key.split(' ')
    if (m !== method) continue
    const names = []
    const re = new RegExp('^' + pattern.replace(/:(\w+)/g, (_, n) => { names.push(n); return '([^/]+)' }) + '$')
    const hit = path.match(re)
    if (hit) { handler = h; params = Object.fromEntries(names.map((n, i) => [n, decodeURIComponent(hit[i + 1])])); break }
  }
  if (!handler) return Promise.reject(Object.assign(new Error(`No mock handler for ${method} ${path}`), { response: respond(404, { message: 'Not implemented in mock mode.' }) }))
  try {
    const body = typeof config.data === 'string' ? JSON.parse(config.data) : config.data
    return respond(200, await handler(body, { params, query: config.params }))
  } catch (e) {
    return Promise.reject(Object.assign(e, { response: respond(e.status ?? 500, { message: e.message }) }))
  }
}

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  headers: { 'Content-Type': 'application/json' },
  ...(USE_MOCK ? { adapter: mockAdapter } : {}),
})

<<<<<<< HEAD
const readSession = () => {
  try { return JSON.parse(localStorage.getItem('fai_session') || sessionStorage.getItem('fai_session') || 'null') } catch { return null }
}
apiClient.interceptors.request.use((cfg) => {
  const token = readSession()?.token
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})
// Expired or invalid session: clear it and send the user to the login page (the API is the source of truth).
apiClient.interceptors.response.use((r) => r, (err) => {
  const url = err?.config?.url ?? ''
  if (!USE_MOCK && err?.response?.status === 401 && !url.startsWith('/auth/') && readSession()) {
    localStorage.removeItem('fai_session'); sessionStorage.removeItem('fai_session')
    if (!location.pathname.startsWith('/login')) location.assign('/login')
  }
  return Promise.reject(err)
})

export const errorMessage = (e) => {
  if (e?.response?.data?.message) return e.response.data.message
  // No response at all: the backend is not reachable (not running, wrong URL, or blocked by CORS).
  if (e?.code === 'ERR_NETWORK' || e?.message === 'Network Error')
    return `Cannot reach the server at ${apiClient.defaults.baseURL}. Make sure the backend is running (uvicorn) and that VITE_API_BASE_URL is correct.`
  return e?.message || 'Something went wrong. Try again.'
}
=======
apiClient.interceptors.request.use((cfg) => {
  const token = JSON.parse(localStorage.getItem('fai_session') || 'null')?.token
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})

export const errorMessage = (e) => e?.response?.data?.message || e?.message || 'Something went wrong. Try again.'
>>>>>>> origin/main
