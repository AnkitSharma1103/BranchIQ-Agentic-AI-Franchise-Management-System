import { apiClient } from './apiClient'
// Two-step orchestration. A real backend can collapse both into one LangGraph call.
export const agentService = {
  list: () => apiClient.get('/agents').then((r) => r.data),
  route: (message) => apiClient.post('/agents/route', { message }).then((r) => r.data),
  saveInsight: (runId) => apiClient.post('/ai/insights', { runId }).then((r) => r.data),
  insights: () => apiClient.get('/ai/insights').then((r) => r.data),
  deleteInsight: (id) => apiClient.delete(`/ai/insights/${id}`).then((r) => r.data),
  chat: ({ agentId, message, routed = false, online = true }) => apiClient.post('/agents/chat', { agentId, message, routed, online }).then((r) => r.data),
}
