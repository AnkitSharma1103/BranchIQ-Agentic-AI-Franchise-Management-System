import { useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { Bookmark, Sparkles, Database, Trash2, ChevronDown, ArrowLeft } from 'lucide-react'
import { useAsync } from '../../hooks/useAsync'
import { agentService } from '../../services/agentService'
import { errorMessage } from '../../services/apiClient'
import { PageHeader, ErrorState, EmptyState, Skeleton } from '../../components/common/ui'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import MessageBlocks from '../../components/ai/MessageBlocks'
import { useBusiness } from '../../context/BusinessContext'

const when = (iso) => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export default function SavedInsights() {
  const { isOwner } = useBusiness()
  const { data, loading, error, reload } = useAsync(agentService.insights)
  const [open, setOpen] = useState(null), [del, setDel] = useState(null)
  const remove = async () => { try { await agentService.deleteInsight(del.id); toast.success('Insight deleted'); setDel(null); reload() } catch (e) { toast.error(errorMessage(e)) } }
  return (
    <div className="space-y-6">
      <PageHeader title="Saved insights" text={isOwner ? 'Answers your team saved, plus every AI-generated insight, across the business.' : 'Your saved answers and the AI insights generated for you.'}>
        <Link to="/ai-agents" className="btn-outline"><ArrowLeft size={16} />Back to AI Agents</Link>
      </PageHeader>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading && !data ? <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-20" />)}</div>
        : !data?.length ? <EmptyState icon={Bookmark} title="No saved insights yet" text="Ask an agent a question and choose ‘Save insight’ under its answer. AI-generated insights are saved automatically." /> : (
        <ul className="space-y-3">{data.map((i) => (
          <li key={i.id} className="card overflow-hidden">
            <div className="flex items-center gap-3 p-4">
              <button onClick={() => setOpen(open === i.id ? null : i.id)} aria-expanded={open === i.id} className="flex min-w-0 flex-1 items-center gap-3 text-left">
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${i.source === 'gemini' ? 'bg-primary/10 text-primary' : 'bg-canvas text-muted'}`}>{i.source === 'gemini' ? <Sparkles size={19} /> : <Database size={19} />}</span>
                <span className="min-w-0 flex-1"><span className="block truncate font-semibold">{i.title}</span>
                  <span className="block truncate text-xs text-muted">{i.agentName} · {i.source === 'gemini' ? 'AI-generated' : 'Data answer'} · {when(i.createdAt)}{isOwner && ` · ${i.author}`}</span></span>
                <ChevronDown size={18} className={`shrink-0 text-muted transition-transform ${open === i.id ? 'rotate-180' : ''}`} />
              </button>
              {(isOwner || i.mine) && <button onClick={() => setDel(i)} aria-label={`Delete ${i.title}`} className="rounded-lg p-2 text-danger hover:bg-canvas"><Trash2 size={17} /></button>}
            </div>
            {open === i.id && <div className="border-t border-line bg-canvas/50 p-4"><MessageBlocks blocks={i.blocks} onHandoff={() => {}} /></div>}
          </li>))}</ul>)}
      <ConfirmDialog open={!!del} title="Delete this insight?" text="It is removed from the saved list. The original conversation is not affected." confirmLabel="Delete" danger onClose={() => setDel(null)} onConfirm={remove} />
    </div>
  )
}
