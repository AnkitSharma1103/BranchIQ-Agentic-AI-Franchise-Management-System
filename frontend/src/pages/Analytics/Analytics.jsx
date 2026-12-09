import { useState } from 'react'
import { ComposedChart, Area, Line, BarChart, Bar, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { Activity, ArrowUpRight, IndianRupee, TrendingUp, Target, ShieldAlert, UserX, Users, CalendarCheck, CalendarClock, Sparkles, Cpu, PackageCheck, BarChart3 } from 'lucide-react'
import { useAsync } from '../../hooks/useAsync'
import { useBranchOptions } from '../../hooks/useAction'
import { analyticsService } from '../../services/analyticsService'
import { PageHeader, KpiCard, ChartCard, Select, StatusBadge, Skeleton, ErrorState, EmptyState } from '../../components/common/ui'
import Donut from '../../components/charts/Donut'
import { inr, lakh, num, fmtDate } from '../../utils/format'
import { useBusiness } from '../../context/BusinessContext'

const TABS = [['overview', 'Overview'], ['forecast', 'Revenue forecast'], ['segments', 'Customer segments'], ['churn', 'Retention risk'], ['demand', 'Booking demand']]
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
  const [tab, setTab] = useState('overview'), [branchId, setBranchId] = useState('')
  const { can, isOwner } = useBusiness()
  const branches = useBranchOptions()
  const params = { branchId: branchId || undefined }
  const tabs = TABS.filter(([id]) => id === 'overview' || (id === 'forecast' && can('sales.view')) || ((id === 'segments' || id === 'churn') && can('finance.confidential')) || (id === 'demand' && can('appointments.manage')))
  const selectedTab = tabs.some(([id]) => id === tab) ? tab : 'overview'
  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader title="Business intelligence" text="A data science view of performance, momentum, and what may be coming next.">
        {(branches.data?.length ?? 0) > 1 && <Select label="Branch filter" value={branchId} onChange={setBranchId} all="All branches" options={branches.data.map((b) => ({ value: b.id, label: b.name }))} />}
      </PageHeader>
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#0B1B3A] via-[#12345A] to-[#0D766E] px-6 py-6 text-white sm:px-8">
        <div className="pointer-events-none absolute -right-12 -top-24 h-64 w-64 rounded-full border-[36px] border-white/5" />
        <div className="relative flex flex-wrap items-end justify-between gap-5"><div><p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-teal-200"><Activity size={15} />FranchiseAI intelligence</p><h2 className="mt-3 text-2xl font-bold sm:text-3xl">See the signal behind the numbers.</h2><p className="mt-2 max-w-2xl text-sm text-white/75">Explore real branch data, spot operational pressure early, and compare a short term forecast with the recent trend.</p></div>
          <div className="rounded-2xl border border-white/15 bg-white/10 px-4 py-3 backdrop-blur"><p className="text-xs text-white/70">Access scope</p><p className="mt-1 font-semibold">{isOwner ? 'All branches' : 'Your assigned branches'}</p></div></div>
      </section>
      <div role="tablist" aria-label="Analytics views" className="flex gap-1 overflow-x-auto rounded-xl border border-line bg-white p-1">
        {tabs.map(([id, l]) => <button key={id} role="tab" aria-selected={selectedTab === id} onClick={() => setTab(id)} className={`whitespace-nowrap rounded-lg px-4 py-2.5 text-sm font-medium transition-colors ${selectedTab === id ? 'bg-primary text-white shadow-sm' : 'text-muted hover:bg-canvas hover:text-ink'}`}>{l}</button>)}
      </div>
      {selectedTab === 'overview' && <Overview params={params} />}{selectedTab === 'forecast' && <Forecast params={params} />}{selectedTab === 'segments' && <Segments params={params} />}{selectedTab === 'churn' && <Churn params={params} />}{selectedTab === 'demand' && <Demand params={params} />}
    </div>
  )
}

function Overview({ params }) {
  const q = useAsync(() => analyticsService.overview(params), [params.branchId])
  return <Load q={q}>{(d) => {
    const v = d.kpis, available = d.available
    return <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {available.sales && <KpiCard icon={IndianRupee} label="Revenue · last 30 days" value={inr(v.revenue30)} delta={v.hasRevenueBaseline ? v.revenueChange : undefined} />}
        {available.sales && <KpiCard icon={BarChart3} label="Completed sales" value={num(v.sales30)} tone="info" />}
        {available.appointments && <KpiCard icon={CalendarCheck} label="Bookings · last 30 days" value={num(v.appointments30)} tone="success" />}
        {available.appointments && <KpiCard icon={Target} label="Cancellation rate" value={`${v.cancellationRate}%`} tone={v.cancellationRate >= 10 ? 'warning' : 'primary'} />}
        {available.customers && <KpiCard icon={Users} label="New customers" value={num(v.newCustomers30)} tone="info" />}
        {available.customers && <KpiCard icon={Users} label="Returning customers" value={`${v.returningCustomerRate}%`} tone="success" />}
        {available.inventory && <KpiCard icon={PackageCheck} label="Products to review" value={num(v.lowStock)} tone={v.lowStock ? 'warning' : 'success'} />}
        {available.employees && <KpiCard icon={Users} label="Active team" value={num(v.activeEmployees)} tone="primary" />}
        {available.sales && <KpiCard icon={TrendingUp} label="Average ticket" value={inr(v.avgTicket)} tone="success" />}
      </div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.7fr)_minmax(280px,0.8fr)]">
        <ChartCard title="Revenue trend and 14 day outlook" action={<span className="rounded-full bg-canvas px-3 py-1 text-xs text-muted">Actuals + forecast</span>}>
          {available.sales ? <div className="h-[330px]"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={d.revenueSeries} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} minTickGap={26} /><YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={k} width={58} />
            <Tooltip formatter={(value, name) => [inr(value), name]} labelStyle={{ color: '#0B1B3A' }} /><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
            <Area dataKey="lower" name="Forecast range" stackId="range" stroke="none" fill="transparent" isAnimationActive={false} /><Area dataKey="spread" name="Forecast uncertainty" stackId="range" stroke="none" fill="#99F6E4" fillOpacity={0.65} isAnimationActive={false} />
            <Line dataKey="actual" name="Actual revenue" stroke="#0B1B3A" strokeWidth={2.5} dot={false} connectNulls={false} /><Line dataKey="forecast" name="Expected revenue" stroke="#0D9488" strokeWidth={2.5} strokeDasharray="6 4" dot={false} connectNulls={false} />
          </ComposedChart></ResponsiveContainer></div> : <EmptyState title="Sales data is not available to your account" />}
        </ChartCard>
        <section className="overflow-hidden rounded-2xl bg-[#F0FDFA] p-5 ring-1 ring-teal-900/5">
          <p className="flex items-center gap-2 text-sm font-semibold text-[#0F766E]"><Sparkles size={17} />Forward view</p>
          {available.sales ? <><p className="mt-4 text-sm text-muted">Expected revenue</p><p className="mt-1 text-3xl font-bold tracking-tight text-ink">{inr(d.forecast.next7)}</p><p className="text-sm text-muted">next 7 days</p>
            <div className="my-4 h-px bg-teal-900/10" /><div className="flex items-center justify-between gap-3"><span className="text-sm text-muted">30 day projection</span><span className="font-semibold">{inr(d.forecast.next30)}</span></div>
            <div className="mt-3 flex items-center justify-between gap-3"><span className="text-sm text-muted">vs previous 30 days</span>{d.forecast.growth30 == null ? <span className="text-xs text-muted">Baseline forming</span> : <span className={`inline-flex items-center gap-1 text-sm font-semibold ${d.forecast.growth30 >= 0 ? 'text-success' : 'text-danger'}`}><ArrowUpRight size={15} />{d.forecast.growth30}%</span>}</div>
            <div className="mt-4 rounded-xl bg-white/80 p-3 text-xs leading-relaxed text-muted"><strong className="text-ink">{d.forecast.quality}:</strong> {d.forecast.historyDays} days of sales history; recent 14 day backtest error was {d.forecast.backtestError}%. Treat this as a directional estimate; accuracy improves with complete, consistent sales history.</div>
          </> : <p className="mt-3 text-sm text-muted">Revenue forecasting is hidden because your account does not have sales access.</p>}
        </section>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard title="Branch performance · last 30 days">{available.sales && d.branches.length ? <div className="h-72"><ResponsiveContainer width="100%" height="100%"><BarChart data={d.branches} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="name" tick={axis} tickLine={false} axisLine={false} /><YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={k} /><Tooltip formatter={(x) => inr(x)} /><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} /><Bar dataKey="revenue" name="Last 30 days" fill="#0D9488" radius={[6, 6, 0, 0]} /><Bar dataKey="previous" name="Previous 30 days" fill="#CBD5E1" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyState title="Branch comparison is not available" />}</ChartCard>
        <ChartCard title="Revenue mix by category">{available.sales && d.categoryMix.length ? <div className="mx-auto max-w-[520px]"><Donut data={d.categoryMix.map((x) => ({ name: x.name, value: x.value, label: inr(x.value) }))} center={inr(d.categoryMix.reduce((a, x) => a + x.value, 0))} centerLabel="revenue" /></div> : <EmptyState title="Category insights will appear as sales are recorded" />}</ChartCard>
      </div>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
        <ChartCard title="Booking patterns by weekday">{available.appointments ? <div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={d.weekdayDemand} margin={{ top: 8, right: 10, left: -12, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="day" tick={axis} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip formatter={(x) => [x, 'Bookings · last 90 days']} /><Bar dataKey="appointments" name="Bookings" fill="#2563EB" radius={[7, 7, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyState title="Booking data is not available" />}</ChartCard>
        <ChartCard title="Signals to investigate" action={<span className="text-xs text-muted">From your recent data</span>}><div className="space-y-3">{d.insights.map((x, i) => <div key={i} className={`rounded-xl border p-4 ${x.kind === 'warning' ? 'border-amber-200 bg-amber-50/70' : x.kind === 'positive' ? 'border-emerald-200 bg-emerald-50/70' : 'border-line bg-canvas/70'}`}><p className="flex items-center gap-2 text-sm font-semibold"><span className={`h-2 w-2 rounded-full ${x.kind === 'warning' ? 'bg-amber-500' : x.kind === 'positive' ? 'bg-emerald-500' : 'bg-blue-500'}`} />{x.title}</p><p className="mt-1.5 pl-4 text-sm leading-relaxed text-muted">{x.detail}</p></div>)}</div></ChartCard>
      </div>
      <p className="text-xs text-muted">Analytics use completed sales, recorded bookings, and current operational records. Forecasts use a weekday seasonal baseline and a damped trend; this is a statistical estimate, not a guarantee.</p>
    </>
  }}</Load>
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

function Segments({ params }) {
  const q = useAsync(() => analyticsService.segmentation(params), [params.branchId])
  return (
    <Load q={q}>{(d) => (<>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{d.segments.map((s, i) => <KpiCard key={s.name} icon={Users} label={s.name} value={`${s.count} (${s.share}%)`} tone={['primary', 'info', 'success', 'warning'][i]} />)}</div>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Segment distribution"><Donut data={d.segments.map((s) => ({ name: s.name, value: s.count, label: String(s.count) }))} center={d.total} centerLabel="customers" /></ChartCard>
        <ChartCard title="Segment profile" className="lg:col-span-2"><div className="overflow-x-auto"><table className="w-full min-w-[520px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{['Segment', 'Customers', 'Avg spend', 'Avg visits', 'Revenue share'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.segments.map((s) => <tr key={s.name} className="border-b border-line last:border-0"><td className="py-3 pr-4"><StatusBadge status={s.name} /></td><td className="pr-4">{s.count}</td><td className="pr-4">{inr(s.avgSpend)}</td><td className="pr-4">{s.avgVisits}</td><td>{s.revenueShare}%</td></tr>)}</tbody></table></div></ChartCard>
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Top customers" className="lg:col-span-2">{d.top.length ? <div className="overflow-x-auto"><table className="w-full min-w-[520px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{['Customer', 'Branch', 'Visits', 'Total spent', 'Last visit'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.top.map((c) => <tr key={c.id} className="border-b border-line last:border-0"><td className="py-3 pr-4 font-medium">{c.name}</td><td className="pr-4">{c.branchName}</td><td className="pr-4">{c.visits}</td><td className="pr-4">{inr(c.totalSpend)}</td><td>{fmtDate(c.lastVisit)}</td></tr>)}</tbody></table></div> : <EmptyState title="No customers yet" />}</ChartCard>
        <Insights title="Customer insights" items={d.insights} />
      </div>
      <Model m={d.model} />
    </>)}</Load>
  )
}

const RISK_COLOR = { Low: '#16A34A', Medium: '#F59E0B', High: '#EF4444' }
function Churn({ params }) {
  const q = useAsync(() => analyticsService.churn(params), [params.branchId])
  return (
    <Load q={q}>{(d) => (<>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard icon={ShieldAlert} label="High-risk customers" value={d.distribution[2].count} tone="warning" /><KpiCard icon={UserX} label="Medium-risk customers" value={d.distribution[1].count} tone="info" />
        <KpiCard icon={IndianRupee} label="Revenue at risk (3 months)" value={inr(d.revenueAtRisk)} /><KpiCard icon={Target} label="Avg churn probability" value={`${Math.round(d.avgProbability * 100)}%`} tone="success" />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Risk distribution"><div className="h-60"><ResponsiveContainer width="100%" height="100%"><BarChart data={d.distribution} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="name" tick={axis} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip formatter={(v) => [v, 'Customers']} /><Bar dataKey="count" radius={[6, 6, 0, 0]}>{d.distribution.map((x) => <Cell key={x.name} fill={RISK_COLOR[x.name]} />)}</Bar></BarChart></ResponsiveContainer></div>
          <p className="mt-2 text-xs text-muted">Low under 30%, Medium 30–60%, High over 60% chance of not returning in 30 days.</p></ChartCard>
        <ChartCard title="Customers at risk" className="lg:col-span-2">{d.atRisk.length ? <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{['Customer', 'Last visit', 'Churn risk', 'Lifetime value', 'Suggested action'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.atRisk.map((c) => <tr key={c.id} className="border-b border-line last:border-0"><td className="py-3 pr-4"><p className="font-medium">{c.name}</p><p className="text-xs text-muted">{c.branchName}</p></td><td className="pr-4 text-muted">{c.daysSince} days ago</td>
            <td className="pr-4"><div className="flex items-center gap-2"><div className="h-1.5 w-16 rounded-full bg-line"><div className="h-full rounded-full" style={{ width: `${c.probability * 100}%`, background: c.probability >= 0.6 ? '#EF4444' : '#F59E0B' }} /></div><span className="text-xs font-semibold">{Math.round(c.probability * 100)}%</span></div></td><td className="pr-4">{inr(c.lifetimeValue)}</td><td className="text-xs">{c.action}</td></tr>)}</tbody></table></div> : <EmptyState title="No customers at risk" />}</ChartCard>
      </div>
      <ChartCard title="Retention recommendations"><div className="grid gap-3 md:grid-cols-3">{d.recommendations.map((r) => <div key={r.title} className="rounded-xl bg-primary/5 p-4"><div className="flex items-start justify-between gap-2"><p className="text-sm font-semibold text-primary">{r.title}</p><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${r.impact === 'High' ? 'bg-primary text-white' : 'bg-primary/10 text-primary'}`}>{r.impact}</span></div><p className="mt-2 text-sm">{r.detail}</p></div>)}</div></ChartCard>
      <Model m={d.model} />
    </>)}</Load>
  )
}

function Demand({ params }) {
  const q = useAsync(() => analyticsService.demand(params), [params.branchId])
  return (
    <Load q={q}>{(d) => (<>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard icon={CalendarCheck} label="Expected, next 7 days" value={d.expectedNext7} /><KpiCard icon={CalendarClock} label="Already booked (7 days)" value={d.bookedNext7} tone="success" />
        <KpiCard icon={CalendarCheck} label="Expected, next 14 days" value={d.expectedNext14} tone="info" /><KpiCard icon={TrendingUp} label="Busiest day" value={d.peakDay} tone="warning" />
      </div>
      <ChartCard title="Daily appointments: actual and expected"><div className="h-72"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={d.series} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} minTickGap={22} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip /><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="actual" name="Actual" fill="#0B1B3A" radius={[4, 4, 0, 0]} /><Bar dataKey="expected" name="Expected" fill="#2DD4BF" radius={[4, 4, 0, 0]} /></ComposedChart></ResponsiveContainer></div></ChartCard>
      <div className="grid gap-6 lg:grid-cols-3">
        <ChartCard title="Branch-wise demand (next 7 days)"><div className="h-60"><ResponsiveContainer width="100%" height="100%"><BarChart data={d.byBranch} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="name" tick={axis} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} /><Tooltip formatter={(v) => [v, 'Expected']} /><Bar dataKey="expected7" fill="#0D9488" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div></ChartCard>
        <ChartCard title="Service demand" className="lg:col-span-2"><div className="overflow-x-auto"><table className="w-full min-w-[460px] text-sm"><thead><tr className="border-b border-line text-left text-muted">{['Service', 'Bookings', 'Share', 'Last 7 days vs before'].map((h) => <th key={h} className="pb-3 pr-4 font-medium">{h}</th>)}</tr></thead>
          <tbody>{d.byService.slice(0, 8).map((s) => <tr key={s.service} className="border-b border-line last:border-0"><td className="py-3 pr-4 font-medium">{s.service}</td><td className="pr-4">{s.bookings}</td><td className="pr-4"><div className="flex items-center gap-2"><div className="h-1.5 w-16 rounded-full bg-line"><div className="h-full rounded-full bg-primary" style={{ width: `${s.share * 3}%`, maxWidth: '100%' }} /></div>{s.share}%</div></td><td className={s.trend >= 0 ? 'text-success' : 'text-danger'}>{s.trend >= 0 ? '+' : ''}{s.trend}%</td></tr>)}</tbody></table></div></ChartCard>
      </div>
      <Insights title="Demand insights" items={d.insights} /><Model m={d.model} />
    </>)}</Load>
  )
}
