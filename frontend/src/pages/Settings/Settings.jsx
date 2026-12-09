import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { Building2, UserRound, Users, Sparkles, Copy, Loader2, ShieldCheck } from 'lucide-react'
import { useBusiness } from '../../context/BusinessContext'
import { useAuthStore } from '../../stores/authStore'
import { useAsync } from '../../hooks/useAsync'
import { extraService } from '../../services/extraService'
import { agentService } from '../../services/agentService'
import { errorMessage } from '../../services/apiClient'
import { PageHeader, ErrorState, Skeleton } from '../../components/common/ui'
import { Field, Input } from '../../components/common/Field'
import { PERMISSIONS } from '../../config/permissions'

const FIELDS = [['name', 'Business name'], ['category', 'Category'], ['phone', 'Phone'], ['email', 'Business email'], ['website', 'Website'], ['address', 'Address'], ['city', 'City'], ['state', 'State'], ['country', 'Country']]

export default function Settings() {
  const { business, user, branches, isOwner, canManageOutlets, can } = useBusiness()
  const updateBusiness = useAuthStore((s) => s.updateBusiness)
  const { data, loading, error, reload } = useAsync(extraService.business)
  const ai = useAsync(() => (can('ai.use') ? agentService.list() : Promise.resolve([])), [])
  const [form, setForm] = useState(null), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  useEffect(() => { if (data) setForm(Object.fromEntries(FIELDS.map(([k]) => [k, data[k] ?? '']))) }, [data])

  const save = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try { const b = await extraService.updateBusiness(form); updateBusiness(b); toast.success('Business settings saved'); reload() } catch (x) { setErr(errorMessage(x)) } finally { setBusy(false) }
  }
  const copy = async () => { try { await navigator.clipboard.writeText(business.businessId); toast.success('Business ID copied') } catch { toast.error('Copy failed') } }
  const geminiOn = ai.data?.[0]?.ai === 'gemini'
  const mine = PERMISSIONS.filter((p) => can(p.key) && p.key !== 'users.invite')

  return (
    <div className="space-y-6">
      <PageHeader title="Settings" text={isOwner ? 'Your business profile, account and access.' : 'Your account and the business you belong to.'} />
      <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <section className="card p-5" aria-label="Business profile">
          <h3 className="flex items-center gap-2 font-semibold"><Building2 size={18} className="text-primary" />Business profile</h3>
          <div className="mt-4 grid gap-3 rounded-xl bg-canvas p-4 text-sm sm:grid-cols-2">
            <div><p className="text-xs text-muted">Business ID</p><p className="flex items-center gap-2 font-mono font-semibold">{business.businessId}<button onClick={copy} aria-label="Copy Business ID" className="text-muted hover:text-ink"><Copy size={14} /></button></p></div>
            <div><p className="text-xs text-muted">Business type</p><p className="font-semibold capitalize">{business.type}</p></div>
          </div>
          {error ? <div className="mt-4"><ErrorState message={error} onRetry={reload} /></div> : loading || !form ? <Skeleton className="mt-4 h-64" /> : (
            <form onSubmit={save} className="mt-4 space-y-4" noValidate>
              <div className="grid gap-4 sm:grid-cols-2">
                {FIELDS.map(([k, label]) => <div key={k} className={k === 'address' ? 'sm:col-span-2' : ''}><Field label={label}><Input value={form[k]} disabled={!isOwner} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></Field></div>)}
              </div>
              {err && <p role="alert" className="rounded-xl bg-danger/10 px-3.5 py-2.5 text-sm text-danger">{err}</p>}
              {isOwner ? <button className="btn-primary" disabled={busy}>{busy ? <><Loader2 size={15} className="animate-spin" />Saving…</> : 'Save changes'}</button>
                : <p className="text-xs text-muted">Only the business owner can change these details.</p>}
            </form>)}
        </section>

        <div className="space-y-6">
          <section className="card p-5" aria-label="Your account">
            <h3 className="flex items-center gap-2 font-semibold"><UserRound size={18} className="text-primary" />Your account</h3>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-muted">Name</dt><dd className="font-medium">{user.name}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">Email</dt><dd className="truncate font-medium">{user.email}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">Role</dt><dd className="font-medium">{{ OWNER: 'Owner', FRANCHISE_OWNER: 'Franchise Owner', MANAGER: 'Manager', STAFF: 'Staff' }[user.role]}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">Branches</dt><dd className="text-right font-medium">{isOwner ? 'All branches' : branches.map((b) => b.name).join(', ') || '—'}</dd></div>
            </dl>
            {!isOwner && <div className="mt-4"><p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-muted"><ShieldCheck size={14} />What you can access</p><div className="flex flex-wrap gap-1.5">{mine.map((p) => <span key={p.key} className="rounded-full bg-primary/10 px-2.5 py-0.5 text-xs text-primary">{p.label}</span>)}</div></div>}
          </section>

          {canManageOutlets && <section className="card p-5" aria-label="Team"><h3 className="flex items-center gap-2 font-semibold"><Users size={18} className="text-primary" />Team &amp; access</h3>
            <p className="mt-2 text-sm text-muted">Invite managers and staff, assign branches and choose what each person can see.</p>
            <Link to="/settings/users" className="btn-outline mt-3 inline-flex">Manage team</Link></section>}

          {can('ai.use') && <section className="card p-5" aria-label="AI assistant"><h3 className="flex items-center gap-2 font-semibold"><Sparkles size={18} className="text-primary" />AI assistant</h3>
            <p className="mt-2 text-sm text-muted">{ai.loading ? 'Checking…' : geminiOn ? 'Online AI (Google Gemini) is connected. Offline analysis always runs too.' : 'Running on the offline analysis engine. An administrator can enable Gemini on the server.'}</p></section>}
        </div>
      </div>
    </div>
  )
}
