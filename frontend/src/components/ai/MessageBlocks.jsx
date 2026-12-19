import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { ArrowRightLeft, Sparkles } from 'lucide-react'
import { Delta } from '../common/ui'
import { agentById } from '../../config/agents'
import { inr, num, lakh } from '../../utils/format'

const fmt = { inr: (v) => inr(v), num: (v) => num(v), pct: (v) => `${v}%` }
const tick = { inr: (v) => (Math.abs(v) >= 100000 ? lakh(v) : Math.abs(v) >= 1000 ? `₹${Math.round(v / 1000)}k` : `₹${v}`), num: (v) => v, pct: (v) => `${v}%` }
const axis = { fontSize: 11, fill: '#64748B' }
const IMPACT = { High: 'bg-primary text-white', Medium: 'bg-primary/10 text-primary', Low: 'bg-line text-muted' }

function Chart({ b }) {
  const two = b.series?.length > 1, f = b.format
  return (
    <div className="rounded-xl border border-line p-3">
      <p className="mb-2 text-xs font-semibold">{b.title}</p>
      <div className="h-52"><ResponsiveContainer width="100%" height="100%">
        {b.kind === 'line' ? (
          <LineChart data={b.data} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} minTickGap={20} /><YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={tick[f]} allowDecimals={false} /><Tooltip formatter={(v) => fmt[f](v)} /><Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
            <Line dataKey="value" name={b.series?.[0]?.name} stroke="#0B1B3A" strokeWidth={2} dot={false} /><Line dataKey="value2" name={b.series?.[1]?.name} stroke="#0D9488" strokeWidth={2} strokeDasharray="5 4" dot={false} /></LineChart>
        ) : (
          <BarChart data={b.data} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}><CartesianGrid vertical={false} stroke="#E2E8F0" /><XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} interval={0} /><YAxis tick={axis} tickLine={false} axisLine={false} tickFormatter={tick[f]} /><Tooltip formatter={(v) => fmt[f](v)} />{two && <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />}
            {two && <Bar dataKey="value2" name={b.series[1].name} fill="#99F6E4" radius={[4, 4, 0, 0]} />}<Bar dataKey="value" name={b.series?.[0]?.name ?? 'Value'} fill="#0D9488" radius={[4, 4, 0, 0]} /></BarChart>
        )}
      </ResponsiveContainer></div>
    </div>
  )
}

function Block({ b, onHandoff }) {
  switch (b.type) {
    case 'text': return <p className="text-sm leading-relaxed">{b.text}</p>
    case 'metrics': return <div className="grid grid-cols-2 gap-2 sm:grid-cols-[repeat(auto-fit,minmax(130px,1fr))]">{b.items.map((m) => <div key={m.label} className="rounded-xl border border-line p-3"><p className="text-xs text-muted">{m.label}</p><p className="mt-0.5 text-base font-bold">{m.value}</p>{m.delta !== undefined && <Delta value={m.delta} />}</div>)}</div>
    case 'table': return (
      <div>{b.caption && <p className="mb-1.5 text-xs font-semibold text-muted">{b.caption}</p>}
        <div className="overflow-x-auto rounded-xl border border-line"><table className="w-full min-w-[420px] text-xs"><thead><tr className="border-b border-line bg-canvas text-left text-muted">{b.columns.map((c) => <th key={c} className="px-3 py-2 font-medium">{c}</th>)}</tr></thead>
          <tbody>{b.rows.map((r, i) => <tr key={i} className={`border-b border-line last:border-0 ${r[0] === 'Total' ? 'bg-canvas font-semibold' : ''}`}>{r.map((c, j) => <td key={j} className={`px-3 py-2 ${j === 0 ? 'font-medium' : ''} ${/^\+\d/.test(c) ? 'text-success' : /^[−-]\d|^−₹/.test(c) ? 'text-danger' : ''}`}>{c}</td>)}</tr>)}</tbody></table></div></div>)
    case 'bullets': return <ul className="list-disc space-y-1.5 pl-5 text-sm">{b.items.map((t) => <li key={t}>{t}</li>)}</ul>
    case 'recommendations': return <div className="space-y-2">{b.items.map((r) => <div key={r.title} className="rounded-xl bg-primary/5 p-3"><div className="flex items-center justify-between gap-2"><p className="text-sm font-semibold text-primary">{r.title}</p><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${IMPACT[r.impact]}`}>{r.impact} impact</span></div><p className="mt-1 text-sm">{r.detail}</p></div>)}</div>
    case 'chart': return <Chart b={b} />
    case 'ai_answer': return <div><p className="whitespace-pre-line text-sm leading-relaxed">{b.text}</p><p className="mt-2 flex items-center gap-1 text-[11px] text-muted"><Sparkles size={12} className="text-primary" />Answered by Gemini from your data · suggestions are never applied automatically</p></div>
    case 'ai_insight': return <div className="rounded-xl border border-primary/30 bg-primary/5 p-3"><p className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-primary"><Sparkles size={14} />AI-generated insight · {b.model}</p><p className="whitespace-pre-line text-sm leading-relaxed">{b.text}</p><p className="mt-2 text-[11px] text-muted">Suggestions only: nothing is changed automatically. The figures above come from your database.</p></div>
    case 'note': return <p className="rounded-lg bg-canvas px-3 py-2 text-xs text-muted">{b.text}</p>
    case 'handoff': return <div><p className="text-sm">{b.text}</p><button onClick={() => onHandoff(b.agentId)} className="btn-primary mt-3 !py-2"><ArrowRightLeft size={15} />Ask the {agentById(b.agentId).short} agent</button></div>
    default: return null
  }
}
export default function MessageBlocks({ blocks, onHandoff }) { return <div className="space-y-3">{blocks.map((b, i) => <Block key={i} b={b} onHandoff={onHandoff} />)}</div> }
