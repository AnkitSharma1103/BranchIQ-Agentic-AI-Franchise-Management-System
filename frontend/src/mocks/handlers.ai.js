import { loadDb } from './db'
import { wait, fail, requireUser } from './util'
import { hasPermission } from '../config/permissions'
import { scopedData } from './collections'
import { AGENTS } from '../config/agents'
import { ENGINE, routeMessage, scoreFor } from './agentEngine'
import { forecastSales, segmentation, churn, demand } from './analyticsEngine'

const need = (db, perm) => { const u = requireUser(db); if (!hasPermission(u, perm)) throw fail(403, 'You don’t have permission to use this feature.'); return u }
const clean = (m) => { const t = String(m ?? '').trim(); if (!t) throw fail(400, 'Type a question first.'); if (t.length > 500) throw fail(400, 'Keep questions under 500 characters.'); return t }
const rand = (a, b) => a + Math.random() * (b - a)

const analytics = (name, fn, ms = 450) => async (_b, { query } = {}) => {
  await wait(ms)
  const db = loadDb(), u = need(db, 'analytics.view')
  if (name === 'forecast' && !hasPermission(u, 'sales.view')) throw fail(403, 'You don’t have permission to view sales analytics.')
  if (['segmentation', 'churn'].includes(name) && !hasPermission(u, 'finance.confidential')) throw fail(403, 'Confidential finance access is required for this report.')
  return fn(scopedData(db, u, query?.branchId), u)
}

export const aiHandlers = {
  'GET /agents': async () => { await wait(150); const db = loadDb(); need(db, 'ai.use'); return AGENTS.map((a) => ({ id: a.id, name: a.name, status: 'online' })) },
  // Step 1 of orchestration: the supervisor picks a specialist.
  'POST /agents/route': async ({ message }) => { await wait(rand(350, 650)); const db = loadDb(); need(db, 'ai.use'); return routeMessage(clean(message)) },
  // Step 2: the chosen specialist answers.
  'POST /agents/chat': async ({ agentId, message, routed }) => {
    const text = clean(message)
    await wait(rand(800, 1500))
    const db = loadDb(), u = need(db, 'ai.use')
    if (!ENGINE[agentId]) throw fail(400, 'Unknown agent.')
    const r = routeMessage(text)
    // Direct chat with an agent whose topic doesn't match: suggest the right specialist instead of guessing.
    if (!routed && r.score > 0 && r.agentId !== agentId && !scoreFor(agentId, text).length)
      return { agentId, at: new Date().toISOString(), blocks: [{ type: 'handoff', agentId: r.agentId, text: `That sounds like a question for the ${r.agentName}. I focus on a different area.` }] }
    return { agentId, at: new Date().toISOString(), blocks: ENGINE[agentId](scopedData(db, u), text) }
  },
  'GET /analytics/overview': analytics('overview', (d, u) => {
    const available = { sales: hasPermission(u, 'sales.view'), customers: hasPermission(u, 'customers.manage'), inventory: hasPermission(u, 'inventory.manage'), employees: hasPermission(u, 'employees.view'), appointments: hasPermission(u, 'appointments.manage') }
    d = { ...d, sales: available.sales ? d.sales : [], customers: available.customers ? d.customers : [], inventory: available.inventory ? d.inventory : [], employees: available.employees ? d.employees : [], appointments: available.appointments ? d.appointments : [] }
    const now = new Date(), today = now.toISOString().slice(0, 10), from = new Date(now.getTime() - 29 * 864e5).toISOString().slice(0, 10), previousFrom = new Date(now.getTime() - 59 * 864e5).toISOString().slice(0, 10)
    const completed = d.sales.filter((s) => s.status === 'Completed'), recent = completed.filter((s) => s.date.slice(0, 10) >= from && s.date.slice(0, 10) <= today), previous = completed.filter((s) => s.date.slice(0, 10) >= previousFrom && s.date.slice(0, 10) < from)
    const revenue = (rows) => rows.reduce((n, s) => n + s.amount, 0), rev = revenue(recent), prev = revenue(previous), f = forecastSales(d)
    const branches = d.branches.map((b) => { const cur = recent.filter((s) => s.branchId === b.id), old = previous.filter((s) => s.branchId === b.id), a = revenue(cur), p = revenue(old); return { name: b.name, revenue: Math.round(a), previous: Math.round(p), sales: cur.length, change: p ? +(((a - p) / p) * 100).toFixed(1) : 0 } }).sort((a, b) => b.revenue - a.revenue)
    const cats = {}; recent.forEach((s) => { const c = s.category || 'Other'; cats[c] = (cats[c] || 0) + s.amount })
    const categoryMix = Object.entries(cats).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([name, value]) => ({ name, value: Math.round(value) }))
    const ap = d.appointments.filter((a) => a.date >= from && a.date <= today), cancelled = ap.filter((a) => a.status === 'Cancelled').length, weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    const weekdayDemand = weekdays.map((day, i) => ({ day, appointments: d.appointments.filter((a) => a.date >= new Date(now.getTime() - 89 * 864e5).toISOString().slice(0, 10) && a.date <= today && a.status !== 'Cancelled' && ((new Date(`${a.date}T00:00:00Z`).getUTCDay() + 6) % 7) === i).length }))
    const lowStock = d.inventory.filter((i) => i.status !== 'In stock').length, customers = d.customers
    const insights = prev ? [{ kind: rev >= prev ? 'positive' : 'warning', title: `Revenue ${rev >= prev ? 'up' : 'down'} ${Math.abs(((rev - prev) / prev) * 100).toFixed(1)}%`, detail: `Completed sales totaled ${Math.round(rev).toLocaleString('en-IN')} in the last 30 days, versus ${Math.round(prev).toLocaleString('en-IN')} in the previous 30.` }] : [{ kind: 'info', title: 'Revenue baseline is forming', detail: `Completed sales totaled ${Math.round(rev).toLocaleString('en-IN')} in the last 30 days. There is not enough previous-period revenue to calculate a meaningful growth rate.` }]
    if (lowStock) insights.push({ kind: 'warning', title: `${lowStock} products need attention`, detail: 'Review items at or below their reorder level before they affect sales.' })
    const historyDays = completed.length ? Math.min(90, Math.floor((Date.now() - Math.min(...completed.map((s) => Date.parse(s.date)))) / 864e5) + 1) : 0
    return { kpis: { revenue30: Math.round(rev), revenueChange: prev ? +(((rev - prev) / prev) * 100).toFixed(1) : null, hasRevenueBaseline: !!prev, sales30: recent.length, avgTicket: recent.length ? Math.round(rev / recent.length) : 0, appointments30: ap.length, cancellationRate: ap.length ? +((cancelled / ap.length) * 100).toFixed(1) : 0, newCustomers30: customers.filter((c) => c.joinedOn >= from && c.joinedOn <= today).length, returningCustomerRate: customers.length ? +((customers.filter((c) => c.visits >= 2).length / customers.length) * 100).toFixed(1) : 0, lowStock, activeEmployees: d.employees.filter((e) => e.status === 'Active').length },
      revenueSeries: [...f.history.slice(-30).map((x) => ({ label: x.label, date: x.date, actual: x.actual, forecast: null, lower: null, spread: null })), ...f.forecast.slice(0, 14).map((x) => ({ label: x.label, date: x.date, actual: null, forecast: x.predicted, lower: x.band[0], spread: Math.max(0, x.band[1] - x.band[0]) }))],
      branches, categoryMix, weekdayDemand, insights, forecast: { next7: f.totals.next7, next30: f.totals.next30, growth30: f.totals.prev30 ? +f.totals.growth30.toFixed(1) : null, backtestError: f.model.backtestError, historyDays, quality: historyDays < 28 ? 'Limited history' : historyDays < 90 ? 'Developing baseline' : '90 day baseline', peakDay: f.peakDay },
      available, period: { from, to: today } }
  }),
  'GET /analytics/forecast': analytics('forecast', forecastSales),
  'GET /analytics/segmentation': analytics('segmentation', segmentation, 350),
  'GET /analytics/churn': analytics('churn', churn),
  'GET /analytics/demand': analytics('demand', demand),
}
