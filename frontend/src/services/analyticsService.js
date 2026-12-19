import { apiClient } from './apiClient'
// Each call maps to one ML model endpoint. Swap the mock for real model services without touching pages.
const get = (path) => (params) => apiClient.get(`/analytics/${path}`, { params }).then((r) => r.data)
export const analyticsService = { forecast: get('forecast'), segmentation: get('segmentation'), churn: get('churn'), demand: get('demand') }
