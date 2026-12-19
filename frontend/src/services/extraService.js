import { apiClient } from './apiClient'
export const extraService = {
  business: () => apiClient.get('/business').then((r) => r.data),
  updateBusiness: (body) => apiClient.patch('/business', body).then((r) => r.data),
  notifications: () => apiClient.get('/notifications').then((r) => r.data),
  attendance: (params) => apiClient.get('/attendance', { params }).then((r) => r.data),
  markAttendance: (body) => apiClient.post('/attendance', body).then((r) => r.data),
  clearAttendance: (employeeId, date) => apiClient.delete(`/attendance/${employeeId}/${date}`).then((r) => r.data),
  attendanceSummary: (params) => apiClient.get('/attendance/summary', { params }).then((r) => r.data),
  report: (params) => apiClient.get('/reports/summary', { params }).then((r) => r.data),
}
