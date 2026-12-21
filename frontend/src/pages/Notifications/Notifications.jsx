import { Link } from 'react-router-dom'
import { AlertTriangle, AlertOctagon, Info, Bell, RefreshCw, ChevronRight } from 'lucide-react'
import { useBusiness } from '../../context/BusinessContext'
import { useAsync } from '../../hooks/useAsync'
import { extraService } from '../../services/extraService'
import { PageHeader, ErrorState, EmptyState, Skeleton } from '../../components/common/ui'

const STYLE = { danger: ['bg-danger/10 text-danger', AlertOctagon], warning: ['bg-warning/15 text-warning', AlertTriangle], info: ['bg-primary/10 text-primary', Info] }

export default function Notifications() {
  const { cfg } = useBusiness()
  const { data, loading, error, reload } = useAsync(extraService.notifications)
  return (
    <div className="space-y-6">
      <PageHeader title="Notifications" text={`Live alerts from your ${cfg.labels.inventory.toLowerCase()}, ${cfg.labels.appointments.toLowerCase()}, ${cfg.labels.customers.toLowerCase()} and sales.`}>
        <button className="btn-outline" onClick={reload} disabled={loading}><RefreshCw size={16} className={loading ? 'animate-spin' : ''} />Refresh</button>
      </PageHeader>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading && !data ? <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-20" />)}</div>
        : !data?.length ? <EmptyState icon={Bell} title="You’re all caught up" text="Nothing needs your attention right now." /> : (
        <ul className="space-y-3">{data.map((n) => { const [cls, Icon] = STYLE[n.level] ?? STYLE.info
          return <li key={n.id}><Link to={n.link} className="card flex items-center gap-4 p-4 transition-colors hover:border-primary">
            <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${cls}`}><Icon size={20} /></span>
            <span className="min-w-0 flex-1"><span className="block text-xs font-medium text-muted">{n.category}</span><span className="block font-semibold">{n.title}</span><span className="block text-sm text-muted">{n.detail}</span></span>
            <ChevronRight size={18} className="shrink-0 text-muted" /></Link></li> })}</ul>)}
    </div>
  )
}
