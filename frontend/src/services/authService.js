import { apiClient } from './apiClient'
export const authService = {
  login: (creds) => apiClient.post('/auth/login', creds).then((r) => r.data),
  sendEmailCode: (payload) => apiClient.post('/auth/email-codes/send', payload).then((r) => r.data),
  verifyEmailCode: (payload) => apiClient.post('/auth/email-codes/verify', payload).then((r) => r.data),
  completePasswordReset: (payload) => apiClient.post('/auth/password-reset/complete', payload).then((r) => r.data),
}
