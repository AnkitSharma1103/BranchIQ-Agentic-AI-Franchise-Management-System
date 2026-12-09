import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { Send, Trash2, CornerDownRight, Wifi, WifiOff, Bookmark, BookmarkCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { useBusiness } from '../../context/BusinessContext'
import { useAsync } from '../../hooks/useAsync'
import { agentService } from '../../services/agentService'
import { errorMessage } from '../../services/apiClient'
import { SUPERVISOR, AGENTS, agentById } from '../../config/agents'
import MessageBlocks from '../../components/ai/MessageBlocks'

const time = (iso) => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })
const id = () => crypto.getRandomValues(new Uint32Array(1))[0].toString(36)
const ALL = [SUPERVISOR, ...AGENTS]

function Typing({ label }) {
  return (
    <div className="flex items-center gap-3" role="status" aria-live="polite">
      <span className="flex gap-1 rounded-2xl bg-canvas px-4 py-3" aria-hidden>{[0, 1, 2].map((i) => <span key={i} className="h-2 w-2 animate-bounce rounded-full bg-muted" style={{ animationDelay: `${i * 150}ms` }} />)}</span>
      <span className="text-xs text-muted">{label}</span>
    </div>
  )
}

export default function AIAgents() {
  const { user } = useBusiness()
  const key = `fai_chat_${user.id}`
  const [threads, setThreads] = useState(() => { try { return JSON.parse(localStorage.getItem(key) || '{}') } catch { return {} } })
  const [active, setActive] = useState('supervisor'), [input, setInput] = useState(''), [pending, setPending] = useState(null)
  const status = useAsync(agentService.list)
  const [useOnline, setUseOnline] = useState(true)
  const geminiReady = status.data?.[0]?.ai === 'gemini'
  // only the agents this role may use are listed by the server
  const visible = status.data ? ALL.filter((a) => a.id === 'supervisor' || status.data.some((s) => s.id === a.id)) : ALL
  const endRef = useRef(null)
  const agent = agentById(active), msgs = threads[active] ?? []

  useEffect(() => { try { localStorage.setItem(key, JSON.stringify(threads)) } catch { /* storage full */ } }, [threads, key])
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs.length, pending, active])

  const push = (k, m) => setThreads((t) => ({ ...t, [k]: [...(t[k] ?? []), { id: id(), at: new Date().toISOString(), ...m }].slice(-60) }))
  const online = (aid) => (status.data ? status.data.find((a) => a.id === aid)?.status === 'online' : null)

  async function saveInsight(m) {
    try {
      await agentService.saveInsight(m.runId)
      setThreads((t) => Object.fromEntries(Object.entries(t).map(([key, list]) => [key, list.map((x) => (x.id === m.id ? { ...x, saved: true } : x))])))
      toast.success('Insight saved')
    } catch (e) { toast.error(errorMessage(e)) }
  }

  async function send(raw, k = active) {
    const text = raw.trim()
    if (!text || pending) return
    setInput(''); push(k, { role: 'user', text }); setPending({ key: k, label: k === 'supervisor' ? 'Supervisor is choosing a specialist…' : `${agentById(k).name} is analysing your data…` })
    try {
      let target = k
      if (k === 'supervisor') {
        const r = await agentService.route(text); target = r.agentId
        if (!r.fallback) push(k, { role: 'route', agentId: target, reason: r.reason, confidence: r.confidence, fallback: r.fallback })
        setPending({ key: k, label: `${agentById(target).name} is analysing your data…` })
      }
      const res = await agentService.chat({ agentId: target, message: text, routed: k === 'supervisor', online: useOnline })
      push(k, { role: 'agent', agentId: res.agentId, blocks: res.blocks, runId: res.runId, source: res.source, via: k === 'supervisor' ? 'Supervisor' : null })
    } catch (e) { push(k, { role: 'error', text: errorMessage(e), retry: text }) }
    finally { setPending(null) }
  }
  const handoff = (aid) => { const last = [...msgs].reverse().find((m) => m.role === 'user')?.text; setActive(aid); if (last) send(last, aid) }
  const clear = () => setThreads((t) => ({ ...t, [active]: [] }))
  const prompts = active === 'supervisor' ? SUPERVISOR.prompts : agent.prompts
  const busy = !!pending

  return (
    <div className="mx-auto flex h-[calc(100dvh-7rem)] min-h-[560px] max-w-[1400px] flex-col gap-4 lg:grid lg:grid-cols-[290px_minmax(0,1fr)]">
      <aside className="shrink-0 lg:overflow-y-auto" aria-label="Agents">
        <div className="flex gap-2 overflow-x-auto pb-1 lg:hidden" role="tablist" aria-label="Agents">
          {visible.map((a) => <button key={a.id} role="tab" aria-selected={active === a.id} onClick={() => setActive(a.id)} className={`flex shrink-0 items-center gap-2 rounded-xl border px-3 py-2 text-sm font-medium ${active === a.id ? 'border-primary bg-primary text-white' : 'border-line bg-white'}`}><a.icon size={16} />{a.short}</button>)}
        </div>
        <div className="hidden space-y-2 lg:block">
          {visible.map((a) => {
            const on = active === a.id, up = a.id === 'supervisor' ? true : online(a.id)
            return (
              <button key={a.id} onClick={() => setActive(a.id)} aria-pressed={on} className={`flex w-full gap-3 rounded-2xl border p-3.5 text-left transition-colors ${on ? 'border-primary bg-primary/5' : 'border-line bg-white hover:border-secondary'} ${a.id === 'supervisor' ? 'mb-3' : ''}`}>
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${on ? 'bg-primary text-white' : 'bg-primary/10 text-primary'}`}><a.icon size={20} /></span>
                <span className="min-w-0 flex-1"><span className="flex items-center justify-between gap-2"><span className="truncate text-sm font-semibold">{a.name}</span>{up !== null && <span className="flex shrink-0 items-center gap-1 text-[11px] text-muted"><span className={`h-2 w-2 rounded-full ${up ? 'bg-success' : 'bg-line'}`} />{up ? 'Online' : 'Offline'}</span>}</span>
                  <span className="mt-0.5 line-clamp-2 text-xs text-muted">{a.description}</span></span>
              </button>
            )
          })}
        </div>
      </aside>

      <section className="card flex min-h-0 flex-1 flex-col overflow-hidden" aria-label={`Conversation with ${agent.name}`}>
        <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-5">
          <div className="flex min-w-0 items-center gap-3"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-primary text-white"><agent.icon size={20} /></span>
            <div className="min-w-0"><h2 className="truncate font-semibold">{agent.name}</h2><p className="truncate text-xs text-muted">{agent.description}</p></div></div>
          <Link to="/ai-insights" className="ml-auto flex shrink-0 items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs font-medium text-muted hover:border-primary hover:text-primary"><Bookmark size={14} />Saved insights</Link>
          <button onClick={() => geminiReady && setUseOnline((v) => !v)} disabled={!geminiReady} title={geminiReady ? 'Switch between online (Gemini) and offline answers' : 'Gemini is not configured on the server: offline engine only'} className={`flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium ${geminiReady && useOnline ? 'border-primary/40 bg-primary/10 text-primary' : 'border-line text-muted'}`}>{geminiReady && useOnline ? <Wifi size={14} /> : <WifiOff size={14} />}{geminiReady ? (useOnline ? 'Online AI on' : 'Offline mode') : 'Offline engine'}</button>
          {msgs.length > 0 && <button onClick={clear} className="btn-ghost shrink-0 !px-3 !py-2" aria-label="Clear conversation"><Trash2 size={16} /><span className="hidden sm:inline">Clear</span></button>}
        </header>

        <div className="flex-1 space-y-5 overflow-y-auto px-4 py-5 sm:px-5" role="log" aria-live="polite">
          {!msgs.length && !(pending?.key === active) && (
            <div className="mx-auto max-w-md py-8 text-center"><span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-primary/10 text-primary"><agent.icon size={28} /></span>
              <h3 className="mt-4 text-lg font-semibold">{active === 'supervisor' ? 'Ask anything about your business' : `Ask ${agent.name}`}</h3><p className="mt-1 text-sm text-muted">{agent.description} Answers use only the data your role is allowed to see. {geminiReady && useOnline ? 'Google Gemini answers your message directly and can complete supported tasks.' : 'Running on the offline analysis engine.'}</p>
              <div className="mt-5 flex flex-col gap-2">{prompts.map((p) => <button key={p} onClick={() => send(p)} className="rounded-xl border border-line px-4 py-2.5 text-left text-sm hover:border-primary hover:bg-primary/5">{p}</button>)}</div></div>)}

          {msgs.map((m) => {
            if (m.role === 'user') return <motion.div key={m.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col items-end"><p className="max-w-[85%] rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-sm text-white">{m.text}</p><span className="mt-1 text-[11px] text-muted">{time(m.at)}</span></motion.div>
            if (m.role === 'route') { const a = agentById(m.agentId); return <div key={m.id} className="flex justify-center"><span className="inline-flex max-w-full flex-wrap items-center justify-center gap-1.5 rounded-full bg-canvas px-3 py-1.5 text-xs text-muted"><CornerDownRight size={13} />Supervisor routed to <strong className="text-ink">{a.name}</strong> · {m.reason} · {Math.round(m.confidence * 100)}% confidence</span></div> }
            if (m.role === 'error') return <div key={m.id} className="rounded-xl bg-danger/10 px-4 py-3 text-sm text-danger" role="alert">{m.text}{m.retry && <button className="ml-3 font-semibold underline" onClick={() => send(m.retry)}>Retry</button>}</div>
            const a = agentById(m.agentId)
            return (
              <motion.div key={m.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="flex gap-3">
                <span className="mt-5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"><a.icon size={16} /></span>
                <div className="min-w-0 max-w-[min(100%,46rem)] flex-1"><p className="mb-1 text-xs font-semibold">{a.name}{m.via && <span className="ml-2 font-normal text-muted">via {m.via}</span>}</p>
                  <div className="rounded-2xl rounded-tl-md bg-white p-4 ring-1 ring-line"><MessageBlocks blocks={m.blocks} onHandoff={handoff} /></div><span className="mt-1 flex items-center gap-3 text-[11px] text-muted">{time(m.at)}{m.runId && <button onClick={() => saveInsight(m)} disabled={m.saved} className="inline-flex items-center gap-1 font-medium text-primary hover:underline disabled:text-muted disabled:no-underline">{m.saved ? <><BookmarkCheck size={13} />Saved</> : <><Bookmark size={13} />Save insight</>}</button>}</span></div>
              </motion.div>)
          })}
          {pending?.key === active && <Typing label={pending.label} />}
          <div ref={endRef} />
        </div>

        <footer className="border-t border-line px-4 py-3 sm:px-5">
          {msgs.length > 0 && <div className="mb-2.5 flex gap-2 overflow-x-auto pb-1">{prompts.map((p) => <button key={p} disabled={busy} onClick={() => send(p)} className="shrink-0 rounded-full border border-line px-3 py-1.5 text-xs hover:border-primary hover:text-primary disabled:opacity-50">{p}</button>)}</div>}
          <form onSubmit={(e) => { e.preventDefault(); send(input) }} className="flex gap-2">
            <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={500} disabled={busy && pending?.key === active} placeholder={active === 'supervisor' ? 'Ask something about your business…' : `Ask ${agent.name}…`} aria-label="Message" className="input" />
            <button type="submit" disabled={!input.trim() || busy} aria-label="Send message" className="btn-primary shrink-0 !px-4"><Send size={17} /></button>
          </form>
        </footer>
      </section>
    </div>
  )
}
