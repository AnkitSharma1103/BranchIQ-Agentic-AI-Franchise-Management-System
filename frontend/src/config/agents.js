import { Network, LineChart, Users, Package, UserCog, BrainCircuit, TrendingUp } from 'lucide-react'

// Shared by the UI and mock engine. Production routing and Gemini orchestration live in the backend.
export const SUPERVISOR = {
  id: 'supervisor', name: 'Supervisor', short: 'Auto-route', icon: Network,
  description: 'Understands your request, answers from your business data, and can carry out supported tasks.',
  prompts: ['Summarize this month’s sales', 'Which customers are at risk?', 'Which products need restocking?', 'Predict future appointments'],
}
export const AGENTS = [
  { id: 'sales', name: 'Sam', short: 'Sales', icon: LineChart, description: 'Sales analyst. Summarises revenue, compares branches and explains what changed.',
    keywords: ['sale', 'revenue', 'income', 'transaction', 'payment', 'compare', 'branch', 'growth', 'turnover', 'summar'],
    prompts: ['Summarize this month’s sales', 'Compare branch performance', 'Identify revenue changes'] },
  { id: 'customers', name: 'Max', short: 'Customers', icon: Users, description: 'Customer analyst. Finds at-risk and high-value customers and tracks retention.',
    keywords: ['customer', 'client', 'retention', 'churn', 'risk', 'loyal', 'vip', 'high-value', 'segment'],
    prompts: ['Which customers are at risk?', 'Show customer retention insights', 'Identify high-value customers'] },
  { id: 'inventory', name: 'Mia', short: 'Inventory', icon: Package, description: 'Inventory manager. Flags low stock and suggests what to reorder and when.',
    keywords: ['stock', 'inventory', 'restock', 'reorder', 'product', 'suppl', 'out of stock'],
    prompts: ['Which products need restocking?', 'Show low-stock products'] },
  { id: 'staff', name: 'Ben', short: 'Staff', icon: UserCog, description: 'Staff analyst. Tracks team performance, workload and coverage.',
    keywords: ['staff', 'employee', 'stylist', 'perform', 'team', 'productiv', 'leave'],
    prompts: ['How is staff performing?', 'Who are my top performers?'] },
  { id: 'analyst', name: 'Lily', short: 'Analyst', icon: BrainCircuit, description: 'Business analyst. Reviews the whole business, finds weaknesses and recommends fixes.',
    keywords: ['analy', 'weak', 'improve', 'recommend', 'overall', 'business', 'strategy', 'kpi', 'health'],
    prompts: ['Analyze business performance', 'Identify weaknesses', 'Recommend improvements'] },
  { id: 'demand', name: 'Leo', short: 'Demand', icon: TrendingUp, description: 'Demand forecaster. Predicts bookings and shows which services are in demand.',
    keywords: ['predict', 'forecast', 'demand', 'future', 'upcoming', 'busy', 'peak', 'expected', 'appointment', 'booking'],
    prompts: ['Predict future appointments', 'Identify high-demand services'] },
]
export const agentById = (id) => (id === 'supervisor' ? SUPERVISOR : AGENTS.find((a) => a.id === id))
