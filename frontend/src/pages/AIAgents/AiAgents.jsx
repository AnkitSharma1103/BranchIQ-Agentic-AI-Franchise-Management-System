import { useEffect, useState } from 'react'
import { Bot, Sparkles, AlertTriangle, IndianRupee, Package, UserX, Send } from 'lucide-react'
import { useBusiness } from '../../context/BusinessContext'
import { PageHeader, KpiCard, ChartCard, StatusBadge } from '../../components/common/ui'
import { inr } from '../../utils/format'

const BACKEND_URL = 'https://agentic-ai-franchise-management.onrender.com/api/v1'

export default function AIAgents() {
  const { user } = useBusiness()
  const [prompt, setPrompt] = useState('Analyze sales anomalies, payroll, low stock, and churn risk')
  const [messages, setMessages] = useState([
    {
      role: 'agent',
      text: `Hello ${user?.name?.split(' ')[0] || 'there'}! BranchIQ's 4 Supabase-connected AI Agents are ready. Ask about sales forecasts, staff payroll, low-stock inventory, or customer churn.`,
    },
  ])
  const [overview, setOverview] = useState({ sales_ml: [], payroll: [], inventory: [], churn: [] })
  const [loading, setLoading] = useState(false)
  const [backendLive, setBackendLive] = useState(false)

  useEffect(() => {
    fetch(`${BACKEND_URL}/ai/overview`)
      .then((r) => r.json())
      .then((data) => {
        setOverview({
          sales_ml: data.sales_ml || [],
          payroll: data.payroll || [],
          inventory: data.inventory || [],
          churn: data.churn || [],
        })
        setBackendLive(true)
      })
      .catch(() => setBackendLive(false))
  }, [])

  const sendQuery = async (customPrompt) => {
    const q = customPrompt ?? prompt
    if (!q.trim()) return
    setMessages((prev) => [...prev, { role: 'user', text: q }])
    setPrompt('')
    setLoading(true)
    try {
      const res = await fetch(`${BACKEND_URL}/ai/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: `[User Role: ${user?.role || 'OWNER'}] ${q}` }),
      })
      const data = await res.json()
      setMessages((prev) => [...prev, { role: 'agent', text: data.reply }])
      if (data.sales_ml) {
        setOverview({
          sales_ml: data.sales_ml,
          payroll: data.payroll || [],
          inventory: data.inventory || [],
          churn: data.churn || [],
        })
      }
      setBackendLive(true)
    } catch {
      setMessages((prev) => [...prev, { role: 'agent', text: 'Backend is waking up on Render—please try again in 15 seconds.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        title="BranchIQ Agentic AI & ML Monitor"
        text="4 Live Supabase-Connected AI Agents: Sales ML, Staff Payroll, Inventory Restock & Customer Churn"
      >
        <StatusBadge status={backendLive ? 'Active' : 'Inactive'} />
      </PageHeader>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard icon={Bot} label="Active AI Agents" value="4 Agents Live" />
        <KpiCard icon={AlertTriangle} label="Sales Anomalies" value={`${overview.sales_ml.filter((s) => s.anomaly_detected).length} Flagged`} />
        <KpiCard icon={Package} label="Low Stock Alerts" value={`${overview.inventory.filter((i) => i.reorder_needed).length} Items`} />
        <KpiCard icon={UserX} label="High Churn Risk" value={`${overview.churn.filter((c) => c.churn_risk === 'High Risk').length} Clients`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard title="BranchIQ AI Chatbot" action={<span className="text-xs text-muted">Supabase + FastAPI + LLM</span>}>
          <div className="flex flex-col space-y-4">
            <div className="flex flex-wrap gap-2">
              <button onClick={() => sendQuery('Check salon branch sales and flag ML anomalies')} className="btn-secondary !py-1.5 !text-xs">
                <Sparkles className="mr-1 inline h-3.5 w-3.5" /> Sales Anomaly
              </button>
              <button onClick={() => sendQuery('Calculate monthly staff payroll')} className="btn-secondary !py-1.5 !text-xs">
                <IndianRupee className="mr-1 inline h-3.5 w-3.5" /> Staff Payroll
              </button>
              <button onClick={() => sendQuery('Check low stock inventory and reorder needs')} className="btn-secondary !py-1.5 !text-xs">
                <Package className="mr-1 inline h-3.5 w-3.5" /> Inventory Restock
              </button>
              <button onClick={() => sendQuery('Check customer churn risk and retention actions')} className="btn-secondary !py-1.5 !text-xs">
                <UserX className="mr-1 inline h-3.5 w-3.5" /> Customer Churn
              </button>
            </div>

            <div className="h-72 space-y-3 overflow-y-auto rounded-xl border bg-slate-50/60 p-4 text-sm">
              {messages.map((m, idx) => (
                <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] whitespace-pre-wrap rounded-xl px-4 py-2.5 ${m.role === 'user' ? 'bg-primary text-white' : 'border bg-white text-slate-800 shadow-sm'}`}>
                    {m.text}
                  </div>
                </div>
              ))}
              {loading && <div className="text-xs text-muted">BranchIQ AI Agents are querying Supabase...</div>}
            </div>

            <form onSubmit={(e) => { e.preventDefault(); sendQuery() }} className="flex gap-2">
              <input value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Ask about sales, payroll, inventory, or churn..." className="input flex-1" />
              <button type="submit" disabled={loading} className="btn-primary flex items-center gap-1.5">
                <Send className="h-4 w-4" /> Ask AI
              </button>
            </form>
          </div>
        </ChartCard>

        <ChartCard title="Live 4-Agent Supabase Outputs" action={<span className="text-xs text-muted">Real-Time DB Analytics</span>}>
          <div className="space-y-4 text-sm">
            <div>
              <h4 className="mb-1.5 font-semibold text-slate-700">1. Sales ML Forecast &amp; Anomaly</h4>
              <div className="space-y-1.5">
                {overview.sales_ml.map((s) => (
                  <div key={s.branch} className="flex items-center justify-between rounded-lg border p-2.5">
                    <div>
                      <div className="font-medium">{s.branch}</div>
                      <div className="text-xs text-muted">7D: {inr(s.total_7d_revenue_inr)} • Forecast: {inr(s.ml_next_day_forecast_inr)}</div>
                    </div>
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${s.anomaly_detected ? 'bg-red-100 text-red-700' : 'bg-emerald-100 text-emerald-700'}`}>{s.status}</span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-1.5 font-semibold text-slate-700">2. Staff Payroll Agent</h4>
              <div className="space-y-1.5">
                {overview.payroll.map((p) => (
                  <div key={p.staff_name} className="flex items-center justify-between rounded-lg border p-2">
                    <div><span className="font-medium">{p.staff_name}</span> <span className="text-xs text-muted">({p.days_present}, {p.performance_score}%)</span></div>
                    <div className="font-semibold text-primary">{inr(p.net_payout_inr)}</div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-1.5 font-semibold text-slate-700">3. Inventory &amp; Restock Agent</h4>
              <div className="space-y-1.5">
                {overview.inventory.map((i) => (
                  <div key={i.item_name} className="flex items-center justify-between rounded-lg border p-2">
                    <div><span className="font-medium">{i.item_name}</span> <span className="text-xs text-muted">({i.stock_qty} left • {i.days_until_stockout}d)</span></div>
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${i.reorder_needed ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-700'}`}>
                      {i.reorder_needed ? `Reorder +${i.suggested_reorder_qty}` : 'Stock OK'}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-1.5 font-semibold text-slate-700">4. Customer Churn Agent</h4>
              <div className="space-y-1.5">
                {overview.churn.map((c) => (
                  <div key={c.customer_name} className="flex items-center justify-between rounded-lg border p-2">
                    <div><span className="font-medium">{c.customer_name}</span> <span className="text-xs text-muted">({c.days_inactive}d inactive)</span></div>
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${c.churn_risk === 'High Risk' ? 'bg-red-100 text-red-700' : 'bg-emerald-100 text-emerald-700'}`}>
                      {c.recommended_action}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </ChartCard>
      </div>
    </div>
  )
}
