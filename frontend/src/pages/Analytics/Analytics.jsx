import { useState } from 'react'
import { ComposedChart, Area, Line, BarChart, Bar, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { FlaskConical, IndianRupee, TrendingUp, Target, ShieldAlert, UserX, Users, CalendarCheck, CalendarClock, Sparkles, Cpu } from 'lucide-react'
import { useBusiness } from '../../context/BusinessContext'
import { useAsync } from '../../hooks/useAsync'
import { useBranchOptions } from '../../hooks/useAction'
import { analyticsService } from '../../services/analyticsService'
import { PageHeader, KpiCard, ChartCard, Select, StatusBadge, Skeleton, ErrorState, EmptyState } from '../../components/common/ui'
import Donut from '../../components/charts/Donut'
import { inr, lakh, num, fmtDate } from '../../utils/format'

const axis = { fontSize: 12, fill: '#64748B' }
const k = (v) => (v >= 100000 ? lakh(v) : v >= 1000 ? `₹${Math.round(v / 1000)}k` : `₹${v}`)

const Model = ({ m }) => (
  <p className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl bg-canvas px-4 py-2.5 text-xs text-muted"><Cpu size={14} className="text-primary" /><span>Model: <strong className="text-ink">{m.name}</strong></span><span>Data: {m.trainedOn}</span>{m.backtestError !== undefined && <span>Backtest error (last 14 days): <strong className="text-ink">{m.backtestError}%</strong></span>}{m.interval && <span>{m.interval}</span>}{m.note && <span>{m.note}</span>}</p>
)
const Insights = ({ title = 'Insights', items }) => (
  <div className="rounded-2xl bg-primary/10 p-5"><p className="flex items-center gap-2 font-semibold text-primary"><Sparkles size={18} />{title}</p><ul className="mt-3 space-y-2.5 text-sm">{items.map((t) => <li key={t}>{t}</li>)}</ul></div>
)
function Load({ q, rows = 3, children }) {
  if (q.error) return <ErrorState message={q.error} onRetry={q.reload} />
  if (q.loading && !q.data) return <div className="space-y-5"><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}</div><Skeleton className="h-80" /></div>
  return <div className={`space-y-6 ${q.loading ? 'opacity-60' : ''}`}>{children(q.data)}</div>
}

export default function Analytics() {
  const { cfg } = useBusiness()
  const [tab, setTab] = useState('forecast'), [branchId, setBranchId] = useState('')
  const branches = useBranchOptions()
  const params = { branchId: branchId || undefined }
  const tabs = [['forecast', 'Sales forecasting'], ['segments', `${cfg.labels.customer} segmentation`], ['churn', `${cfg.labels.customer} retention risk`], ['demand', `${cfg.labels.appointments} prediction`]]
  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader title="Analytics" text={`Forecasts, ${cfg.labels.customers.toLowerCase()} segments, retention risk and ${cfg.labels.appointments.toLowerCase()} demand.`}>
        {(branches.data?.length ?? 0) > 1 && <Select label="Branch filter" value={branchId} onChange={setBranchId} all="All branches" options={branches.data.map((b) => ({ value: b.id, label: b.name }))} />}
      </PageHeader>
      {/* <div className="flex items-start gap-3 rounded-xl border border-warning/40 bg-warning/10 px-4 py-3 text-sm" role="note"><FlaskConical size={18} className="mt-0.5 shrink-0 text-[#B45309]" /><p><strong>Demonstration data.</strong> Predictions come from simple statistical models run on this browser’s simulated records, not trained ML models. The analytics service layer is ready to connect to real model endpoints.</p></div> */}
      <div role="tablist" className="flex gap-1 overflow-x-auto border-b border-line">
        {tabs.map(([id, l]) => <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium ${tab === id ? 'border-primary text-primary' : 'border-transparent text-muted hover:text-ink'}`}>{l}</button>)}
      </div>
      {tab === 'forecast' && <Forecast params={params} />}{tab === 'segments' && <Segments params={params} cfg={cfg} />}{tab === 'churn' && <Churn params={params} cfg={cfg} />}{tab === 'demand' && <Demand params={params} cfg={cfg} />}
    </div>
  )
}

function Forecast({ params }) {
  const [h, setH] = useState(7)
  const q = useAsync(() => analyticsService.forecast(params), [params.branchId])
  return (
    <Load q={q}>{(d) => {
      const fc = d.forecast.slice(0, h), last = d.history[d.history.length - 1]
      const data = [...d.history.map((x, i) => (i === d.history.length - 1 ? { ...x, predicted: x.actual, band: [x.actual, x.actual] } : x)), ...fc]
      const t = d.totals, total = h === 7 ? t.next7 : t.next30, g = h === 7 ? t.growth7 : t.growth30, range = h === 7 ? t.range7 : t.range30
      return (<>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard icon={IndianRupee} label={`Predicted revenue, next ${h} days`} value={inr(total)} delta={g} />
          <KpiCard icon={Target} label="Likely range (80%)" value={`${k(range[0])} – ${k(range[1])}`} tone="info" />
          <KpiCard icon={TrendingUp} label={h === 7 ? 'Avg week, last 4 weeks' : 'Actual, last 30 days'} value={inr(h === 7 ? t.weekAvg : t.prev30)} tone="success" />
          <KpiCard icon={Cpu} label="Backtest error" value={`${d.model.backtestError}%`} tone="warning" />
        </div>
        <ChartCard title="Revenue: actual and forecast" action={<div className="flex rounded-xl border border-line p-0.5" role="group" aria-label="Horizon">{[7, 30].map((n) => <button key={n} aria-pressed={h === n} onClick={() => setH(n)} className={`rounded-lg px-3 py-1.5 text-xs font-medium ${h === n ? 'bg-primary text-white' : 'text-muted'}`}>{n} days</button>)}</div>}>
          <div className="h-80"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={data} margin={{ top: 8, right: 8, left: -4, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} minTickGap={22} /><YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={k} width={56} />
            <Tooltip formatter={(v, n) => (Array.isArray(v) ? `${inr(v[0])} – ${inr(v[1])}` : inr(v))} /><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
            <Area dataKey="band" name="80% range" stroke="none" fill="#0D9488" fillOpacity={0.15} /><Line dataKey="actual" name="Actual" stroke="#0B1B3A" strokeWidth={2} dot={false} /><Line dataKey="predicted" name="Forecast" stroke="#0D9488" strokeWidth={2.5} strokeDasharray="6 4" dot={false} />
          </ComposedChart></ResponsiveContainer></div>
        </ChartCard>
        <div className="grid gap-6 lg:grid-cols-2">
          <Insights title="Forecast summary" items={[d.summary, `The 80% range is wide for single days. Treat the totals as the reliable number.`]} />
          <ChartCard title="Forecast totals"><dl className="divide-y divide-line text-sm">{[['Next 7 days', inr(t.next7), t.growth7, 'vs 4-week avg'], ['Next 30 days', inr(t.next30), t.growth30, 'vs last 30 days']].map(([l, v, gr, vs]) => <div key={l} className="flex items-center justify-between py-3"><dt className="text-muted">{l} <span className="text-xs">({vs})</span></dt><dd className="font-semibold">{v} <span className={`ml-2 text-xs ${gr >= 0 ? 'text-success' : 'text-danger'}`}>{gr >= 0 ? '+' : ''}{gr.toFixed(1)}%</span></dd></div>)}</dl></ChartCard>
        </div>
        <Model m={d.model} />
      </>)
    }}</Load>
  )
}

function Segments({ params, cfg }) {
  const q = useAsync(() => analyticsService.segmentation(params), [params.branchId])
  return (
    <Load q={q}>{(d) => (<>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{d.segments.map((s, i) => <KpiCard key={s.name} icon={Users} label={s.name} value={`${s.count} (${s.share}%)`} tone={['primary', 'info', 'success', 'warning'][i]} />)}</div>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Segment distribution"><Donut data={d.segments.map((s) => ({ name: s.name, value: s.count, label: String(s.count) }))} center={d.total} centerLabel={cfg.labels.customers.toLowerCase()} /></ChartCard>
        <ChartCard title="Segment profile" className="lg:col-span-2"><div className="overflow-x-auto"><table className="w-full min-w-[520px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{['Segment', cfg.labels.customers, 'Avg spend', `Avg ${cfg.labels.activity.toLowerCase()}`, 'Revenue share'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.segments.map((s) => <tr key={s.name} className="border-b border-line last:border-0"><td className="py-3 pr-4"><StatusBadge status={s.name} /></td><td className="pr-4">{s.count}</td><td className="pr-4">{inr(s.avgSpend)}</td><td className="pr-4">{s.avgVisits}</td><td>{s.revenueShare}%</td></tr>)}</tbody></table></div></ChartCard>
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title={`Top ${cfg.labels.customers.toLowerCase()}`} className="lg:col-span-2">{d.top.length ? <div className="overflow-x-auto"><table className="w-full min-w-[520px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{[cfg.labels.customer, 'Branch', cfg.labels.activity, 'Total spent', 'Last activity'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.top.map((c) => <tr key={c.id} className="border-b border-line last:border-0"><td className="py-3 pr-4 font-medium">{c.name}</td><td className="pr-4">{c.branchName}</td><td className="pr-4">{c.visits}</td><td className="pr-4">{inr(c.totalSpend)}</td><td>{fmtDate(c.lastVisit)}</td></tr>)}</tbody></table></div> : <EmptyState title={`No ${cfg.labels.customers.toLowerCase()} yet`} />}</ChartCard>
        <Insights title={`${cfg.labels.customer} insights`} items={d.insights} />
      </div>
      <Model m={d.model} />
    </>)}</Load>
  )
}

const RISK_COLOR = { Low: '#16A34A', Medium: '#F59E0B', High: '#EF4444' }
function Churn({ params, cfg }) {
  const q = useAsync(() => analyticsService.churn(params), [params.branchId])
  return (
    <Load q={q}>{(d) => (<>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard icon={ShieldAlert} label={`High-risk ${cfg.labels.customers.toLowerCase()}`} value={d.distribution[2].count} tone="warning" /><KpiCard icon={UserX} label={`Medium-risk ${cfg.labels.customers.toLowerCase()}`} value={d.distribution[1].count} tone="info" />
        <KpiCard icon={IndianRupee} label="Revenue at risk (3 months)" value={inr(d.revenueAtRisk)} /><KpiCard icon={Target} label="Avg churn probability" value={`${Math.round(d.avgProbability * 100)}%`} tone="success" />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Risk distribution"><div className="h-60"><ResponsiveContainer width="100%" height="100%"><BarChart data={d.distribution} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="name" tick={axis} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip formatter={(v) => [v, cfg.labels.customers]} /><Bar dataKey="count" radius={[6, 6, 0, 0]}>{d.distribution.map((x) => <Cell key={x.name} fill={RISK_COLOR[x.name]} />)}</Bar></BarChart></ResponsiveContainer></div>
          <p className="mt-2 text-xs text-muted">Low under 30%, Medium 30–60%, High over 60% chance of not returning in 30 days.</p></ChartCard>
        <ChartCard title={`${cfg.labels.customers} at risk`} className="lg:col-span-2">{d.atRisk.length ? <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{[cfg.labels.customer, 'Last activity', 'Churn risk', 'Lifetime value', 'Suggested action'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.atRisk.map((c) => <tr key={c.id} className="border-b border-line last:border-0"><td className="py-3 pr-4"><p className="font-medium">{c.name}</p><p className="text-xs text-muted">{c.branchName}</p></td><td className="pr-4 text-muted">{c.daysSince} days ago</td>
            <td className="pr-4"><div className="flex items-center gap-2"><div className="h-1.5 w-16 rounded-full bg-line"><div className="h-full rounded-full" style={{ width: `${c.probability * 100}%`, background: c.probability >= 0.6 ? '#EF4444' : '#F59E0B' }} /></div><span className="text-xs font-semibold">{Math.round(c.probability * 100)}%</span></div></td><td className="pr-4">{inr(c.lifetimeValue)}</td><td className="text-xs">{c.action}</td></tr>)}</tbody></table></div> : <EmptyState title="No customers at risk" />}</ChartCard>
      </div>
      <ChartCard title={`${cfg.labels.customers} retention recommendations`}><div className="grid gap-3 md:grid-cols-3">{d.recommendations.map((r) => <div key={r.title} className="rounded-xl bg-primary/5 p-4"><div className="flex items-start justify-between gap-2"><p className="text-sm font-semibold text-primary">{r.title}</p><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${r.impact === 'High' ? 'bg-primary text-white' : 'bg-primary/10 text-primary'}`}>{r.impact}</span></div><p className="mt-2 text-sm">{r.detail}</p></div>)}</div></ChartCard>
      <Model m={d.model} />
    </>)}</Load>
  )
}

function Demand({ params, cfg }) {
  const q = useAsync(() => analyticsService.demand(params), [params.branchId])
  return (
    <Load q={q}>{(d) => (<>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard icon={CalendarCheck} label={`${cfg.labels.appointments}, next 7 days`} value={d.expectedNext7} /><KpiCard icon={CalendarClock} label={`Already scheduled (${cfg.labels.appointments.toLowerCase()}, 7 days)`} value={d.bookedNext7} tone="success" />
        <KpiCard icon={CalendarCheck} label={`${cfg.labels.appointments}, next 14 days`} value={d.expectedNext14} tone="info" /><KpiCard icon={TrendingUp} label="Busiest day" value={d.peakDay} tone="warning" />
      </div>
      <ChartCard title={`Daily ${cfg.labels.appointments.toLowerCase()}: actual and expected`}><div className="h-72"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={d.series} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} minTickGap={22} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip /><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="actual" name="Actual" fill="#0B1B3A" radius={[4, 4, 0, 0]} /><Bar dataKey="expected" name="Expected" fill="#2DD4BF" radius={[4, 4, 0, 0]} /></ComposedChart></ResponsiveContainer></div></ChartCard>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Branch-wise demand (next 7 days)"><div className="h-60"><ResponsiveContainer width="100%" height="100%"><BarChart data={d.byBranch} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="name" tick={axis} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip formatter={(v) => [v, 'Expected']} /><Bar dataKey="expected7" fill="#0D9488" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div></ChartCard>
        <ChartCard title={`${cfg.labels.appointmentItem} demand`} className="lg:col-span-2"><div className="overflow-x-auto"><table className="w-full min-w-[460px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{[cfg.labels.appointmentItem, cfg.labels.appointments, 'Share', 'Last 7 days vs before'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.byService.slice(0, 8).map((s) => <tr key={s.service} className="border-b border-line last:border-0"><td className="py-3 pr-4 font-medium">{s.service}</td><td className="pr-4">{s.bookings}</td><td className="pr-4"><div className="flex items-center gap-2"><div className="h-1.5 w-16 rounded-full bg-line"><div className="h-full rounded-full bg-primary" style={{ width: `${s.share * 3}%`, maxWidth: '100%' }} /></div>{s.share}%</div></td><td className={s.trend >= 0 ? 'text-success' : 'text-danger'}>{s.trend >= 0 ? '+' : ''}{s.trend}%</td></tr>)}</tbody></table></div></ChartCard>
      </div>
      <Insights title="Demand insights" items={d.insights} /><Model m={d.model} />
    </>)}</Load>
  )
}
