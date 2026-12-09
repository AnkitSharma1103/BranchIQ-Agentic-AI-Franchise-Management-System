import { apiClient } from './apiClient'
// Each call maps to a tenant-scoped backend analytics endpoint; mock mode serves demo equivalents.
const get = (path) => (params) => apiClient.get(`/analytics/${path}`, { params }).then((r) => r.data)
export const analyticsService = { overview: get('overview'), forecast: get('forecast'), segmentation: get('segmentation'), churn: get('churn'), demand: get('demand') }
