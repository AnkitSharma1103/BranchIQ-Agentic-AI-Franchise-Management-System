import { useState } from 'react'
import { toast } from 'sonner'
import { ClipboardCheck, Download, CheckCircle2, Clock, XCircle } from 'lucide-react'
import { useBusiness } from '../../context/BusinessContext'
import { useAsync } from '../../hooks/useAsync'
import { useBranchOptions } from '../../hooks/useAction'
import { extraService } from '../../services/extraService'
import { errorMessage } from '../../services/apiClient'
import { PageHeader, KpiCard, Select, ErrorState, EmptyState, Skeleton, StatusBadge } from '../../components/common/ui'
import { exportCsv } from '../../utils/csv'
import { initials } from '../../utils/format'

const STATUSES = ['Present', 'Late', 'Half-day', 'Absent', 'On leave']
const TONE = { Present: 'border-success bg-success/10 text-success', Late: 'border-warning bg-warning/15 text-warning', 'Half-day': 'border-warning bg-warning/15 text-warning', Absent: 'border-danger bg-danger/10 text-danger', 'On leave': 'border-primary bg-primary/10 text-primary' }
const today = () => new Date().toISOString().slice(0, 10)
const SUM_CSV = [['empCode', 'ID'], ['name', 'Employee'], ['branchName', 'Branch'], ['present', 'Present'], ['late', 'Late'], ['halfDay', 'Half-day'], ['absent', 'Absent'], ['onLeave', 'On leave'], ['rate', 'Attendance %']].map(([key, label]) => ({ key, label }))

export default function Attendance() {
  const [tab, setTab] = useState('day'), [date, setDate] = useState(today()), [branch, setBranch] = useState('')
  const branches = useBranchOptions()
  const multi = (branches.data?.length ?? 0) > 1
  const bsel = multi && <Select label="Branch" value={branch} onChange={setBranch} all="All branches" options={(branches.data ?? []).map((b) => ({ value: b.id, label: b.name }))} />
  return (
    <div className="space-y-6">
      <PageHeader title="Attendance" text="Mark who is in each day and see attendance rates over the last 30 days.">
        <div className="flex rounded-xl border border-line bg-white p-1 text-sm font-medium" role="tablist">{[['day', 'Daily sheet'], ['summary', 'Last 30 days']].map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-lg px-3.5 py-1.5 ${tab === k ? 'bg-primary text-white' : 'text-muted'}`}>{l}</button>)}</div>
      </PageHeader>
      {tab === 'day' ? <Sheet date={date} setDate={setDate} branch={branch} bsel={bsel} /> : <Summary branch={branch} bsel={bsel} />}
    </div>
  )
}

function Sheet({ date, setDate, branch, bsel }) {
  const { cfg } = useBusiness()
  const { data, loading, error, reload } = useAsync(() => extraService.attendance({ date, branchId: branch || undefined }), [date, branch])
  const [saving, setSaving] = useState(null)
  const rows = data?.rows ?? []
  const count = (s) => rows.filter((r) => r.status === s).length
  const save = async (r, patch) => {
    const next = { ...r, ...patch }
    setSaving(r.employeeId)
    try { await extraService.markAttendance({ employeeId: r.employeeId, date, status: next.status, checkIn: next.checkIn, checkOut: next.checkOut, note: next.note }); await reload() }
    catch (e) { toast.error(errorMessage(e)) } finally { setSaving(null) }
  }
  const clear = async (r) => { setSaving(r.employeeId); try { await extraService.clearAttendance(r.employeeId, date); await reload() } catch (e) { toast.error(errorMessage(e)) } finally { setSaving(null) } }
  return (
    <>
      <div className="card flex flex-wrap items-end gap-3 p-4">
        <label className="text-sm"><span className="label">Date</span><input type="date" className="input" value={date} max={today()} onChange={(e) => e.target.value && setDate(e.target.value)} /></label>
        {bsel}
        <button className="btn-outline" onClick={() => setDate(today())} disabled={date === today()}>Today</button>
      </div>
      {!loading && data && <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard icon={CheckCircle2} label="Present" value={count('Present')} /><KpiCard icon={Clock} label="Late / half-day" value={count('Late') + count('Half-day')} />
        <KpiCard icon={XCircle} label="Absent" value={count('Absent')} /><KpiCard icon={ClipboardCheck} label="Not marked yet" value={rows.filter((r) => !r.status).length} /></div>}
      {error ? <ErrorState message={error} onRetry={reload} /> : loading && !data ? <Skeleton className="h-72" /> : !rows.length ? <EmptyState icon={ClipboardCheck} title={`No ${cfg.labels.staff.toLowerCase()} to mark`} text={`Add ${cfg.labels.staff.toLowerCase()} first, then mark their attendance here.`} /> : (
        <div className="card divide-y divide-line">
          {rows.map((r) => (
            <div key={r.employeeId} className={`flex flex-wrap items-center gap-3 p-3.5 ${saving === r.employeeId ? 'opacity-60' : ''}`}>
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-primary/10 text-sm font-semibold text-primary">{initials(r.name)}</span>
              <div className="min-w-[150px] flex-1"><p className="font-semibold">{r.name}</p><p className="text-xs text-muted">{r.position} · {r.branchName}</p></div>
              <div className="flex flex-wrap gap-1.5" role="group" aria-label={`Attendance for ${r.name}`}>
                {STATUSES.map((s) => <button key={s} onClick={() => (r.status === s ? clear(r) : save(r, { status: s }))} aria-pressed={r.status === s} disabled={saving === r.employeeId}
                  className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium ${r.status === s ? TONE[s] : 'border-line text-muted hover:border-primary'}`}>{s}</button>)}
              </div>
              {(r.status === 'Present' || r.status === 'Late' || r.status === 'Half-day') && (
                <div className="flex items-center gap-1.5 text-xs text-muted">
                  <input type="time" aria-label={`${r.name} check-in`} className="input !w-[110px] !py-1.5" defaultValue={r.checkIn ?? ''} onBlur={(e) => e.target.value !== (r.checkIn ?? '') && save(r, { checkIn: e.target.value || null })} />to
                  <input type="time" aria-label={`${r.name} check-out`} className="input !w-[110px] !py-1.5" defaultValue={r.checkOut ?? ''} onBlur={(e) => e.target.value !== (r.checkOut ?? '') && save(r, { checkOut: e.target.value || null })} />
                </div>)}
            </div>))}
        </div>)}
    </>
  )
}

function Summary({ branch, bsel }) {
  const { cfg } = useBusiness()
  const { data, loading, error, reload } = useAsync(() => extraService.attendanceSummary({ branchId: branch || undefined }), [branch])
  const rows = data?.rows ?? []
  const tone = (r) => (r == null ? 'text-muted' : r >= 92 ? 'text-success' : r >= 80 ? 'text-warning' : 'text-danger')
  return (
    <>
      <div className="card flex flex-wrap items-center gap-3 p-4">{bsel}{data && <p className="text-sm text-muted">{data.from} to {data.to}{data.averageRate != null && <> · average attendance <strong className="text-ink">{data.averageRate}%</strong></>}</p>}
        <button className="btn-outline ml-auto" disabled={!rows.length} onClick={() => exportCsv(`attendance-${data.from}-to-${data.to}.csv`, SUM_CSV.map((col) => col.key === 'name' ? { ...col, label: cfg.labels.staffMember } : col), rows)}><Download size={16} />Export CSV</button></div>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading && !data ? <Skeleton className="h-72" /> : !rows.length ? <EmptyState icon={ClipboardCheck} title="No attendance records yet" text="Mark attendance on the daily sheet and the rates appear here." /> : (
        <div className="card overflow-x-auto"><table className="w-full text-sm"><thead><tr className="border-b border-line bg-canvas text-left text-muted">{[cfg.labels.staffMember, 'Branch', 'Present', 'Late', 'Half-day', 'Absent', 'On leave', 'Attendance'].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}</tr></thead>
          <tbody>{rows.map((r) => <tr key={r.employeeId} className="border-b border-line last:border-0"><td className="px-4 py-3 font-medium">{r.name}<span className="block text-xs font-normal text-muted">{r.empCode}</span></td><td className="px-4">{r.branchName}</td>
            <td className="px-4">{r.present}</td><td className="px-4">{r.late}</td><td className="px-4">{r.halfDay}</td><td className="px-4">{r.absent}</td><td className="px-4">{r.onLeave}</td>
            <td className={`px-4 font-semibold ${tone(r.rate)}`}>{r.rate == null ? '—' : `${r.rate}%`}</td></tr>)}</tbody></table></div>)}
    </>
  )
}
