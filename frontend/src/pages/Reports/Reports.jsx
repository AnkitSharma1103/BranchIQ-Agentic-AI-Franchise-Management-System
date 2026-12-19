import { useState } from 'react'
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { Download, IndianRupee, Receipt, Users, CalendarCheck, TrendingUp } from 'lucide-react'
import { useAsync } from '../../hooks/useAsync'
import { useBranchOptions } from '../../hooks/useAction'
import { extraService } from '../../services/extraService'
import { PageHeader, KpiCard, ChartCard, ErrorState, Skeleton, Select } from '../../components/common/ui'
import { Input } from '../../components/common/Field'
import { exportCsv } from '../../utils/csv'
import { inr, num } from '../../utils/format'

const iso = (d) => d.toISOString().slice(0, 10)
const ago = (n) => iso(new Date(Date.now() - n * 864e5))
const PRESETS = [{ value: '7', label: 'Last 7 days' }, { value: '30', label: 'Last 30 days' }, { value: '90', label: 'Last 90 days' }, { value: 'month', label: 'This month' }, { value: 'custom', label: 'Custom range' }]
const CSV = [['txn', 'Transaction'], ['date', 'Date'], ['branch', 'Branch'], ['customer', 'Customer'], ['item', 'Item'], ['category', 'Category'], ['amount', 'Amount (INR)'], ['payment', 'Payment'], ['status', 'Status']].map(([key, label]) => ({ key, label }))

function Table({ title, rows, nameLabel }) {
  return (
    <ChartCard title={title}>
      {!rows.length ? <p className="py-6 text-center text-sm text-muted">No sales in this period.</p> : (
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="border-b border-line text-left text-muted"><th className="py-2 pr-3 font-medium">{nameLabel}</th><th className="pr-3 text-right font-medium">Sales</th><th className="text-right font-medium">Revenue</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.name} className="border-b border-line last:border-0"><td className="py-2.5 pr-3 font-medium">{r.name}</td><td className="pr-3 text-right">{num(r.count)}</td><td className="text-right">{inr(r.revenue)}</td></tr>)}</tbody></table></div>)}
    </ChartCard>
  )
}

export default function Reports() {
  const [preset, setPreset] = useState('30'), [from, setFrom] = useState(ago(29)), [to, setTo] = useState(iso(new Date())), [branch, setBranch] = useState('')
  const branches = useBranchOptions()
  const range = preset === 'custom' ? { frm: from, to } : preset === 'month' ? { frm: iso(new Date(new Date().getFullYear(), new Date().getMonth(), 1)), to: iso(new Date()) } : { frm: ago(Number(preset) - 1), to: iso(new Date()) }
  const { data, loading, error, reload } = useAsync(() => extraService.report({ ...range, branchId: branch || undefined }), [range.frm, range.to, branch])
  const k = data?.kpis
  return (
    <div className="space-y-6">
      <PageHeader title="Reports" text="Sales summary for any period, with a downloadable CSV.">
        <button className="btn-outline" disabled={!data?.rows.length} onClick={() => exportCsv(`sales-${data.from}-to-${data.to}.csv`, CSV, data.rows)}><Download size={16} />Export CSV</button>
      </PageHeader>
      <div className="card flex flex-wrap items-end gap-3 p-4">
        <Select label="Period" value={preset} onChange={setPreset} options={PRESETS} />
        {preset === 'custom' && <><label className="text-sm"><span className="label">From</span><Input type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} /></label><label className="text-sm"><span className="label">To</span><Input type="date" value={to} min={from} max={iso(new Date())} onChange={(e) => setTo(e.target.value)} /></label></>}
        {(branches.data?.length ?? 0) > 1 && <Select label="Branch" value={branch} onChange={setBranch} all="All branches" options={(branches.data ?? []).map((b) => ({ value: b.id, label: b.name }))} />}
        {data && <p className="ml-auto text-xs text-muted">{data.from} to {data.to}</p>}
      </div>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading && !data ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">{[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-24" />)}</div> : data && (<>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <KpiCard icon={IndianRupee} label="Revenue" value={inr(k.revenue)} /><KpiCard icon={Receipt} label="Sales" value={num(k.sales)} />
          <KpiCard icon={TrendingUp} label="Average ticket" value={inr(k.avgTicket)} /><KpiCard icon={Users} label="New customers" value={num(k.newCustomers)} />
          <KpiCard icon={CalendarCheck} label="Appointments done" value={`${num(k.appointments.completed)} / ${num(k.appointments.completed + k.appointments.cancelled + k.appointments.scheduled)}`} />
        </div>
        <ChartCard title="Daily revenue"><div className="h-64"><ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data.daily} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" />
            <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} tickFormatter={(v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : v)} />
            <Tooltip formatter={(v) => [inr(v), 'Revenue']} /><Area type="monotone" dataKey="revenue" stroke="#0D9488" fill="#CCFBF1" strokeWidth={2} /></AreaChart></ResponsiveContainer></div></ChartCard>
        <div className="grid gap-4 lg:grid-cols-2">
          <Table title="By branch" nameLabel="Branch" rows={data.byBranch} /><Table title="By category" nameLabel="Category" rows={data.byCategory} />
          <Table title="By payment method" nameLabel="Method" rows={data.byPayment} /><Table title="Top items" nameLabel="Item" rows={data.topItems} />
        </div>
        {k.refunded > 0 && <p className="text-sm text-muted">{k.refunded} refunded sale{k.refunded === 1 ? '' : 's'} in this period are not counted in revenue.</p>}
      </>)}
    </div>
  )
}
