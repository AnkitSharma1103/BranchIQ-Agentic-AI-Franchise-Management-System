import { apiClient } from './apiClient'

export const authService = {
  login: (creds) =>
    apiClient.post('/auth/login', creds).then((r) => r.data),

  sendRegistrationOtp: (payload) =>
    apiClient.post('/auth/register/send-otp', payload).then((r) => r.data),

  verifyRegistrationOtp: (payload) =>
    apiClient.post('/auth/register/verify-otp', payload).then((r) => r.data),

  forgotPassword: (payload) =>
    apiClient.post('/auth/forgot-password', payload).then((r) => r.data),

  verifyForgotPasswordOtp: (payload) =>
    apiClient.post('/auth/forgot-password/verify-otp', payload).then((r) => r.data),

  resetPassword: (payload) =>
    apiClient.post('/auth/reset-password', payload).then((r) => r.data),
}
