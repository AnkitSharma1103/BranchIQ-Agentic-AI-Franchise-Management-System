// Simulated specialist agents. Each agent has its own handler and builds its answer from the caller's scoped data.
// A real backend (LLM + LangGraph) would replace routeMessage() and ENGINE.
import { AGENTS } from '../config/agents'
import { inr, num } from '../utils/format'
import { churn, segmentation, demand } from './analyticsEngine'

const DAY = 86400000
const T = (text) => ({ type: 'text', text })
const M = (items) => ({ type: 'metrics', items })
const TB = (columns, rows, caption) => ({ type: 'table', columns, rows, caption })
const BL = (items) => ({ type: 'bullets', items })
const REC = (items) => ({ type: 'recommendations', items })
const CH = (kind, title, data, opts = {}) => ({ type: 'chart', kind, title, data, format: 'num', ...opts })
const has = (msg, words) => words.some((w) => msg.toLowerCase().includes(w))
const sum = (a) => a.reduce((t, x) => t + x, 0)
const avg = (a) => (a.length ? sum(a) / a.length : 0)
const growth = (a, b) => (b ? ((a - b) / b) * 100 : 0)
const pc = (n) => `${n >= 0 ? '+' : ''}${n.toFixed(1)}%`
const group = (arr, kf, vf = () => 1) => { const m = {}; arr.forEach((x) => { const k = kf(x); m[k] = (m[k] ?? 0) + vf(x) }); return m }
const win = (sales, from, to) => sales.filter((s) => s.status === 'Completed' && Date.parse(s.date) >= Date.now() - from * DAY && Date.parse(s.date) < Date.now() - to * DAY)
const amt = (a) => sum(a.map((s) => s.amount))
const dateStr = (d) => (d ? new Date(d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '—')
const scope = (d) => (d.branches.length === 1 ? d.branches[0].name : `${d.branches.length} branches`)

// ---------- supervisor routing ----------
export function scoreFor(agentId, msg) {
  const a = AGENTS.find((x) => x.id === agentId)
  return a ? a.keywords.filter((k) => msg.toLowerCase().includes(k)) : []
}
export function routeMessage(msg) {
  const scored = AGENTS.map((a) => ({ a, hits: scoreFor(a.id, msg) })).sort((x, y) => y.hits.length - x.hits.length)
  const best = scored[0]
  if (!best.hits.length) return { agentId: 'analyst', agentName: AGENTS.find((a) => a.id === 'analyst').name, score: 0, confidence: 0.4, fallback: true, reason: 'No strong match, so the Business Analyst will take this one.' }
  return { agentId: best.a.id, agentName: best.a.name, score: best.hits.length, confidence: Math.min(0.98, 0.55 + 0.15 * best.hits.length), fallback: false, reason: `Matched: ${best.hits.slice(0, 3).join(', ')}` }
}

// ---------- Sales Analytics ----------
function salesAgent(d, msg) {
  const cur = win(d.sales, 30, 0), prev = win(d.sales, 60, 30), rev = amt(cur), prevRev = amt(prev)
  const names = d.branches.map((b) => b.name), bc = group(cur, (s) => s.branchName, (s) => s.amount), bp = group(prev, (s) => s.branchName, (s) => s.amount), bt = group(cur, (s) => s.branchName)
  const rows = names.map((n) => ({ n, c: bc[n] ?? 0, p: bp[n] ?? 0, t: bt[n] ?? 0 })).sort((a, b) => b.c - a.c)
  if (!cur.length) return [T('There are no completed sales in the last 30 days for your branches yet. Record a sale and ask again.')]

  if (has(msg, ['compare', 'versus', ' vs ', 'rank', 'best branch'])) {
    const top = rows[0], low = rows[rows.length - 1], fastest = [...rows].sort((a, b) => growth(b.c, b.p) - growth(a.c, a.p))[0]
    return [
      T(`Branch comparison for the last 30 days (${scope(d)}):`),
      CH('bar', 'Revenue by branch', rows.map((r) => ({ label: r.n, value: r.c, value2: r.p })), { format: 'inr', series: [{ key: 'value', name: 'Last 30 days' }, { key: 'value2', name: 'Prior 30 days' }] }),
      TB(['Branch', 'Revenue', 'Share', 'Sales', 'Avg ticket', 'Growth'], rows.map((r) => [r.n, inr(r.c), `${Math.round((r.c / rev) * 100)}%`, num(r.t), inr(r.t ? r.c / r.t : 0), pc(growth(r.c, r.p))])),
      BL([`${top.n} leads with ${inr(top.c)}${rows.length > 1 ? `, ${inr(top.c - low.c)} ahead of ${low.n}` : ''}.`, `${fastest.n} is growing fastest at ${pc(growth(fastest.c, fastest.p))}.`]),
      ...(rows.length > 1 ? [REC([{ title: `Lift ${low.n}`, detail: `Run a weekday offer at ${low.n}. It earns ${Math.round((low.c / rev) * 100)}% of revenue, the lowest share.`, impact: 'Medium' }])] : []),
    ]
  }
  if (has(msg, ['change', 'trend', 'increase', 'decrease', 'why', 'drop', 'rise'])) {
    const cc = group(cur, (s) => s.category, (s) => s.amount), cp = group(prev, (s) => s.category, (s) => s.amount)
    const cats = [...new Set([...Object.keys(cc), ...Object.keys(cp)])].map((k) => ({ k, c: cc[k] ?? 0, p: cp[k] ?? 0, ch: (cc[k] ?? 0) - (cp[k] ?? 0) })).sort((a, b) => Math.abs(b.ch) - Math.abs(a.ch))
    const up = cats.filter((c) => c.ch > 0)[0], down = cats.filter((c) => c.ch < 0)[0]
    const refunds = d.sales.filter((s) => s.status === 'Refunded' && Date.parse(s.date) >= Date.now() - 30 * DAY)
    return [
      T(`Revenue changes, last 30 days versus the 30 days before (${scope(d)}):`),
      M([{ label: 'Revenue', value: inr(rev), delta: growth(rev, prevRev) }, { label: 'Change', value: `${rev - prevRev >= 0 ? '+' : '−'}${inr(Math.abs(rev - prevRev))}` }, { label: 'Sales', value: num(cur.length), delta: growth(cur.length, prev.length) }]),
      CH('bar', 'Change by category', cats.map((c) => ({ label: c.k, value: c.ch })), { format: 'inr', series: [{ key: 'value', name: 'Change vs prior 30 days' }] }),
      TB(['Category', 'Last 30 days', 'Prior 30 days', 'Change'], cats.map((c) => [c.k, inr(c.c), inr(c.p), `${c.ch >= 0 ? '+' : '−'}${inr(Math.abs(c.ch))}`])),
      BL([up ? `${up.k} added the most (+${inr(up.ch)}).` : 'No category grew.', down ? `${down.k} fell the most (−${inr(Math.abs(down.ch))}).` : 'No category declined.', `${refunds.length} refund${refunds.length === 1 ? '' : 's'} in the period (${inr(amt(refunds))}).`]),
    ]
  }
  const pay = group(cur, (s) => s.payment), topPay = Object.entries(pay).sort((a, b) => b[1] - a[1])[0], cats = Object.entries(group(cur, (s) => s.category, (s) => s.amount)).sort((a, b) => b[1] - a[1])[0]
  const top = rows[0], low = rows[rows.length - 1]
  return [
    T(`Here’s the sales summary for the last 30 days (${scope(d)}):`),
    M([{ label: 'Revenue', value: inr(rev), delta: growth(rev, prevRev) }, { label: 'Sales', value: num(cur.length), delta: growth(cur.length, prev.length) }, { label: 'Avg ticket', value: inr(rev / cur.length) }, { label: 'Top payment', value: `${topPay[0]} (${Math.round((topPay[1] / cur.length) * 100)}%)` }]),
    TB(['Branch', 'Revenue', 'Growth'], [...rows.map((r) => [r.n, inr(r.c), pc(growth(r.c, r.p))]), ...(rows.length > 1 ? [['Total', inr(rev), pc(growth(rev, prevRev))]] : [])]),
    BL([`${top.n} is the top-performing branch with ${Math.round((top.c / rev) * 100)}% of revenue.`, `The ${cats[0]} category is the biggest at ${Math.round((cats[1] / rev) * 100)}% of sales.`, ...(rows.length > 1 ? [`${low.n} has the most room to grow (${pc(growth(low.c, low.p))}).`] : [])]),
    ...(rows.length > 1 ? [REC([{ title: `Promote ${low.n}`, detail: `A targeted offer at ${low.n} could improve footfall.`, impact: 'Medium' }])] : []),
  ]
}

// ---------- Customer Intelligence ----------
function customerAgent(d, msg) {
  if (!d.customers.length) return [T('There are no customers in your branches yet.')]
  if (has(msg, ['risk', 'churn', 'lapse', 'leaving', 'lost'])) {
    const c = churn(d), hi = c.distribution[2].count, md = c.distribution[1].count
    return [
      T(`I scored ${c.scored} customers on how likely they are to stop visiting (${scope(d)}):`),
      M([{ label: 'High risk', value: String(hi) }, { label: 'Medium risk', value: String(md) }, { label: 'Revenue at risk (3 mo)', value: inr(c.revenueAtRisk) }]),
      TB(['Customer', 'Branch', 'Last visit', 'Churn risk', 'Lifetime spend'], c.atRisk.slice(0, 8).map((r) => [r.name, r.branchName, `${dateStr(r.lastVisit)} (${r.daysSince}d ago)`, `${Math.round(r.probability * 100)}%`, inr(r.lifetimeValue)])),
      REC(c.recommendations.slice(0, 2)),
    ]
  }
  if (has(msg, ['high-value', 'vip', 'best customer', 'top customer', 'loyal'])) {
    const s = segmentation(d), hv = s.segments[0]
    return [
      T(`Your high-value customers (₹25,000+ lifetime spend) across ${scope(d)}:`),
      M([{ label: 'High-value customers', value: String(hv.count) }, { label: 'Share of revenue', value: `${hv.revenueShare}%` }, { label: 'Avg spend', value: inr(hv.avgSpend) }]),
      TB(['Customer', 'Branch', 'Visits', 'Total spent', 'Last visit'], s.top.slice(0, 8).map((r) => [r.name, r.branchName, String(r.visits), inr(r.totalSpend), dateStr(r.lastVisit)])),
      REC([{ title: 'Reward your best customers', detail: 'Offer priority booking and a loyalty perk. They bring most of your revenue.', impact: 'High' }]),
    ]
  }
  const total = d.customers.length, returning = d.customers.filter((c) => c.visits >= 2).length, fresh = d.customers.filter((c) => Date.now() - Date.parse(c.joinedOn) <= 30 * DAY).length, s = segmentation(d)
  return [
    T(`Customer retention insights for ${scope(d)}:`),
    M([{ label: 'Retention rate', value: `${Math.round((returning / total) * 100)}%` }, { label: 'New (30 days)', value: String(fresh) }, { label: 'Avg visits', value: avg(d.customers.map((c) => c.visits)).toFixed(1) }]),
    CH('bar', 'Customers by segment', s.segments.map((x) => ({ label: x.name, value: x.count }))),
    BL(s.insights),
  ]
}

// ---------- Inventory Management ----------
function inventoryAgent(d) {
  const need = d.inventory.filter((i) => i.status !== 'In stock').sort((a, b) => a.quantity / (a.reorderLevel || 1) - b.quantity / (b.reorderLevel || 1))
  if (!need.length) return [T(`All ${d.inventory.length} products are above their reorder levels. Nothing to restock right now.`)]
  const order = (i) => Math.max(i.reorderLevel * 2 - i.quantity, i.reorderLevel), cost = sum(need.map((i) => order(i) * i.unitPrice))
  const out = need.filter((i) => i.quantity === 0)
  return [
    T(`${need.length} of ${d.inventory.length} products need restocking (${scope(d)}):`),
    M([{ label: 'Out of stock', value: String(out.length) }, { label: 'Low stock', value: String(need.length - out.length) }, { label: 'Est. reorder cost', value: inr(cost) }]),
    TB(['Product', 'Branch', 'Stock', 'Reorder at', 'Order qty', 'Est. cost'], need.slice(0, 10).map((i) => [i.name, i.branchName, String(i.quantity), String(i.reorderLevel), String(order(i)), inr(order(i) * i.unitPrice)])),
    REC([...(out.length ? [{ title: 'Order out-of-stock items today', detail: `${out.slice(0, 3).map((i) => i.name).join(', ')}${out.length > 3 ? ' and more' : ''} are at zero, so sales are being missed.`, impact: 'High' }] : []), { title: 'Order to twice the reorder level', detail: 'This avoids repeat small orders and covers the weekend peak.', impact: 'Medium' }]),
  ]
}

// ---------- Staff Performance ----------
function staffAgent(d, msg) {
  if (!d.employees.length) return [T('There are no employees in your branches yet.')]
  const s = [...d.employees].sort((a, b) => b.performance - a.performance), leave = d.employees.filter((e) => e.status === 'On leave')
  const row = (e) => [e.name, e.branchName, e.position, `${e.performance}%`, String(e.completed)]
  const top = s.slice(0, 5), low = s.slice(-3).reverse()
  const base = [M([{ label: 'Avg performance', value: `${Math.round(avg(s.map((e) => e.performance)))}%` }, { label: 'Employees', value: String(s.length) }, { label: 'On leave', value: String(leave.length) }]), TB(['Employee', 'Branch', 'Position', 'Performance', 'Completed'], top.map(row), 'Top performers')]
  if (has(msg, ['top', 'best', 'leader'])) return [T(`Your top performers across ${scope(d)}:`), ...base, BL([`${top[0].name} (${top[0].branchName}) leads at ${top[0].performance}%.`])]
  return [T(`Staff performance overview for ${scope(d)}:`), ...base, TB(['Employee', 'Branch', 'Position', 'Performance', 'Completed'], low.map(row), 'Needs support'),
    REC([{ title: `Coach ${low[0].name}`, detail: `At ${low[0].performance}%, ${low[0].name} is the lowest. Pair them with ${top[0].name} for a week.`, impact: 'Medium' }, ...(leave.length ? [{ title: 'Check coverage', detail: `${leave.length} employee${leave.length === 1 ? ' is' : 's are'} on leave. Confirm weekend rosters.`, impact: 'Low' }] : [])])]
}

// ---------- Business Analyst ----------
function analystAgent(d, msg) {
  const cur = win(d.sales, 30, 0), prev = win(d.sales, 60, 30), rev = amt(cur), g = growth(rev, amt(prev))
  const names = d.branches.map((b) => b.name), bc = group(cur, (s) => s.branchName, (s) => s.amount), bp = group(prev, (s) => s.branchName, (s) => s.amount)
  const sc = names.map((n) => ({ n, c: bc[n] ?? 0, g: growth(bc[n] ?? 0, bp[n] ?? 0), low: d.inventory.filter((i) => i.branchName === n && i.status !== 'In stock').length, perf: Math.round(avg(d.employees.filter((e) => e.branchName === n).map((e) => e.performance))) }))
  const weakest = [...sc].sort((a, b) => a.g - b.g)[0], ch = churn(d), atRisk = ch.distribution[2].count, lowStock = d.inventory.filter((i) => i.status !== 'In stock').length
  const apps = d.appointments.filter((a) => Date.parse(a.date) < Date.now()), cancel = apps.length ? (apps.filter((a) => a.status === 'Cancelled').length / apps.length) * 100 : 0
  const lowStaff = [...d.employees].sort((a, b) => a.performance - b.performance)[0]
  const weak = [weakest && sc.length > 1 ? `${weakest.n} has the slowest revenue growth (${pc(weakest.g)}).` : null, atRisk ? `${atRisk} customers are at high risk of leaving.` : null, lowStock ? `${lowStock} products are low or out of stock.` : null, cancel > 8 ? `${cancel.toFixed(0)}% of recent bookings were cancelled.` : null, lowStaff && lowStaff.performance < 75 ? `${lowStaff.name} is at ${lowStaff.performance}% performance.` : null].filter(Boolean)
  const recs = [
    ...(weakest && sc.length > 1 ? [{ title: `Run a promotion at ${weakest.n}`, detail: 'Target weekday slots to lift footfall and close the growth gap.', impact: 'High' }] : []),
    ...(atRisk ? [{ title: 'Launch a win-back campaign', detail: `Contact the ${atRisk} high-risk customers this week.`, impact: 'High' }] : []),
    ...(lowStock ? [{ title: 'Reorder low-stock products', detail: 'Place orders before the weekend peak.', impact: 'Medium' }] : []),
    { title: 'Review cancellations', detail: 'Add reminder messages 24 hours before each booking.', impact: 'Low' },
  ]
  if (has(msg, ['weak'])) return [T(`Weak spots I found across ${scope(d)}:`), BL(weak.length ? weak : ['No major weaknesses found. Growth, stock and retention look healthy.']), TB(['Branch', 'Revenue (30d)', 'Growth', 'Low-stock items', 'Avg staff score'], sc.map((r) => [r.n, inr(r.c), pc(r.g), String(r.low), `${r.perf || '—'}%`]), 'Branch scorecard')]
  if (has(msg, ['recommend', 'improve'])) return [T('Here’s what I’d do next, in priority order:'), REC(recs)]
  return [T(`Business performance review for ${scope(d)}:`), M([{ label: 'Revenue (30d)', value: inr(rev), delta: g }, { label: 'Customers at high risk', value: String(atRisk) }, { label: 'Cancellation rate', value: `${cancel.toFixed(0)}%` }, { label: 'Low-stock items', value: String(lowStock) }]), TB(['Branch', 'Revenue (30d)', 'Growth', 'Low-stock items', 'Avg staff score'], sc.map((r) => [r.n, inr(r.c), pc(r.g), String(r.low), `${r.perf || '—'}%`]), 'Branch scorecard'), BL(weak.length ? weak : ['Nothing alarming. Keep growing steadily.']), REC(recs.slice(0, 3))]
}

// ---------- Demand Forecasting ----------
function demandAgent(d, msg) {
  const f = demand(d)
  if (has(msg, ['service', 'high-demand', 'popular', 'busiest service'])) {
    return [T(`Service demand over the recent bookings (${scope(d)}):`), CH('bar', 'Bookings by service', f.byService.slice(0, 8).map((s) => ({ label: s.service, value: s.bookings }))),
      TB(['Service', 'Bookings', 'Share', 'Last 7 days vs before'], f.byService.slice(0, 8).map((s) => [s.service, String(s.bookings), `${s.share}%`, `${s.trend >= 0 ? '+' : ''}${s.trend}%`])), BL(f.insights.slice(0, 2))]
  }
  return [T(`Expected appointments for the next two weeks (${scope(d)}):`), M([{ label: 'Next 7 days', value: String(f.expectedNext7) }, { label: 'Already booked', value: String(f.bookedNext7) }, { label: 'Next 14 days', value: String(f.expectedNext14) }, { label: 'Busiest day', value: f.peakDay }]),
    CH('line', 'Appointments per day', f.series.map((p) => ({ label: p.label, value: p.actual ?? null, value2: p.expected ?? null })), { series: [{ key: 'value', name: 'Actual' }, { key: 'value2', name: 'Expected' }] }), BL(f.insights),
    ...(f.byBranch.length > 1 ? [TB(['Branch', 'Expected next 7 days'], f.byBranch.map((b) => [b.name, String(b.expected7)]))] : [])]
}

export const ENGINE = { sales: salesAgent, customers: customerAgent, inventory: inventoryAgent, staff: staffAgent, analyst: analystAgent, demand: demandAgent }
