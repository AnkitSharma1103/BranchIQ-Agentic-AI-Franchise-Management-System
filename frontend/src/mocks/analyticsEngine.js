// Demonstration "ML": simple statistical models fitted on the scoped mock records.
// Replace with calls to real model services (see services/analyticsService.js).
import { inr } from '../utils/format'

const DAY = 86400000
const iso = (t) => new Date(t).toISOString().slice(0, 10)
const lab = (k) => new Date(k + 'T00:00:00Z').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const dowOf = (k) => new Date(k + 'T00:00:00Z').getUTCDay()
const DOW = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
const sum = (a) => a.reduce((t, x) => t + x, 0)
const avg = (a) => (a.length ? sum(a) / a.length : 0)
const round = (n) => Math.round(n)
const clamp = (n, a, b) => Math.min(b, Math.max(a, n))

// Weekday seasonality + level from the last 4 weeks + damped trend (half the recent slope).
function fit(train) {
  const mean = avg(train.map((p) => p.v)) || 1, tot = Array(7).fill(0), cnt = Array(7).fill(0)
  train.forEach((p) => { tot[p.dow] += p.v; cnt[p.dow]++ })
  const f = tot.map((t, i) => (cnt[i] ? clamp(t / cnt[i] / mean, 0.3, 2.5) : 1))
  const ds = train.map((p) => p.v / f[p.dow]), level = avg(ds.slice(-28)), w = ds.slice(-56), xs = w.map((_, i) => i), mx = avg(xs), my = avg(w)
  const slope = sum(xs.map((x, i) => (x - mx) * (w[i] - my))) / (sum(xs.map((x) => (x - mx) ** 2)) || 1)
  return { f, level, slope, sd: Math.sqrt(avg(train.slice(-56).map((p) => (p.v - f[p.dow] * level) ** 2))) }
}
const predict = (m, h, dow) => Math.max(0, (m.level + 0.5 * m.slope * h) * m.f[dow])

export function forecastSales(d) {
  const N = 90, map = {}
  d.sales.filter((s) => s.status === 'Completed').forEach((s) => { const k = s.date.slice(0, 10); map[k] = (map[k] ?? 0) + s.amount })
  const series = Array.from({ length: N }, (_, i) => { const k = iso(Date.now() - (N - i) * DAY); return { k, v: map[k] ?? 0, dow: dowOf(k) } })
  const m = fit(series), mb = fit(series.slice(0, -14)), sd = m.sd
  const actual14 = sum(series.slice(-14).map((p) => p.v)), pred14 = sum(series.slice(-14).map((p, j) => predict(mb, j + 1, p.dow)))
  const backtestError = actual14 ? (Math.abs(pred14 - actual14) / actual14) * 100 : 0
  const forecast = Array.from({ length: 30 }, (_, j) => {
    const k = iso(Date.now() + j * DAY), p = predict(m, j + 1, dowOf(k))
    return { date: k, label: lab(k), predicted: round(p), band: [round(Math.max(0, p - 1.28 * sd)), round(p + 1.28 * sd)] }
  })
  const next7 = sum(forecast.slice(0, 7).map((x) => x.predicted)), next30 = sum(forecast.map((x) => x.predicted))
  const prev7 = sum(series.slice(-7).map((p) => p.v)), prev30 = sum(series.slice(-30).map((p) => p.v)), weekAvg = sum(series.slice(-28).map((p) => p.v)) / 4
  const g = (a, b) => (b ? ((a - b) / b) * 100 : 0)
  const peak = DOW[m.f.indexOf(Math.max(...m.f))]
  const band = (n) => 1.28 * sd * Math.sqrt(n)
  return {
    history: series.slice(-30).map((p) => ({ date: p.k, label: lab(p.k), actual: round(p.v) })), forecast,
    totals: { next7, next30, prev7, prev30, weekAvg: round(weekAvg), growth7: g(next7, weekAvg), growth30: g(next30, prev30), range7: [round(Math.max(0, next7 - band(7))), round(next7 + band(7))], range30: [round(Math.max(0, next30 - band(30))), round(next30 + band(30))] },
    model: { name: 'Weekday seasonality + damped trend', trainedOn: 'Last 90 days of completed sales', backtestError: +backtestError.toFixed(1), interval: '80% prediction band' },
    peakDay: peak,
    summary: `Expected revenue is ${inr(next7)} over the next 7 days (${g(next7, weekAvg) >= 0 ? '+' : ''}${g(next7, weekAvg).toFixed(1)}% vs your 4-week weekly average) and ${inr(next30)} over 30 days (${g(next30, prev30) >= 0 ? '+' : ''}${g(next30, prev30).toFixed(1)}% vs the last 30). ${peak} is the strongest day of the week.`,
  }
}

const SEGS = ['High-value', 'Regular', 'Occasional', 'At-risk']
export function segmentation(d) {
  const totalSpend = sum(d.customers.map((c) => c.totalSpend)) || 1
  const segments = SEGS.map((s) => { const c = d.customers.filter((x) => x.segment === s); return { name: s, count: c.length, share: d.customers.length ? Math.round((c.length / d.customers.length) * 100) : 0, avgSpend: round(avg(c.map((x) => x.totalSpend))), avgVisits: +avg(c.map((x) => x.visits)).toFixed(1), revenueShare: Math.round((sum(c.map((x) => x.totalSpend)) / totalSpend) * 100) } })
  const hv = segments[0], risk = segments[3]
  return {
    total: d.customers.length, segments, top: [...d.customers].sort((a, b) => b.totalSpend - a.totalSpend).slice(0, 8).map((c) => ({ id: c.id, name: c.name, branchName: c.branchName, visits: c.visits, totalSpend: c.totalSpend, lastVisit: c.lastVisit, segment: c.segment })),
    insights: [`High-value customers are ${hv.share}% of customers but ${hv.revenueShare}% of revenue.`, `${risk.count} customers (${risk.share}%) are at risk of lapsing.`, `Regular customers average ${segments[1].avgVisits} visits. Moving occasional customers to regular is the biggest growth lever.`],
    model: { name: 'Rule-based RFM segmentation', trainedOn: 'Completed sales per customer' },
  }
}

export function churn(d) {
  const by = {}
  d.sales.filter((s) => s.status === 'Completed' && s.customerId).forEach((s) => (by[s.customerId] ??= []).push(Date.parse(s.date)))
  const rows = d.customers.filter((c) => by[c.id]).map((c) => {
    const t = by[c.id].sort((a, b) => a - b), since = (Date.now() - t[t.length - 1]) / DAY
    const gap = t.length > 1 ? (t[t.length - 1] - t[0]) / DAY / (t.length - 1) : 45
    const r = since / Math.max(14, gap), p = 1 / (1 + Math.exp(-2.2 * (r - 1.7)))
    const months = Math.max(1, (Date.now() - t[0]) / (30 * DAY))
    return { id: c.id, name: c.name, branchName: c.branchName, lastVisit: c.lastVisit, daysSince: round(since), probability: +p.toFixed(2), lifetimeValue: c.totalSpend, monthlySpend: c.totalSpend / months, segment: c.segment }
  })
  const level = (p) => (p >= 0.6 ? 'High' : p >= 0.3 ? 'Medium' : 'Low')
  const dist = ['Low', 'Medium', 'High'].map((name) => ({ name, count: rows.filter((r) => level(r.probability) === name).length }))
  const top = rows.filter((r) => r.probability >= 0.3).sort((a, b) => b.probability - a.probability || b.lifetimeValue - a.lifetimeValue).slice(0, 10)
    .map((r) => ({ ...r, action: r.lifetimeValue >= 25000 ? 'Personal call and a priority slot' : r.daysSince > 90 ? '20% win-back offer' : 'Friendly reminder message' }))
  const atRisk = rows.filter((r) => r.probability >= 0.3)
  const revenueAtRisk = round(sum(atRisk.map((r) => r.probability * r.monthlySpend * 3)))
  const high = dist[2].count, vipRisk = rows.filter((r) => r.probability >= 0.6 && r.lifetimeValue >= 25000).length
  return {
    scored: rows.length, distribution: dist, atRisk: top, revenueAtRisk, avgProbability: +avg(rows.map((r) => r.probability)).toFixed(2),
    recommendations: [
      ...(vipRisk ? [{ title: 'Call high-value customers first', detail: `${vipRisk} high-risk customer${vipRisk === 1 ? ' has' : 's have'} spent ₹25,000 or more. A personal call costs little and protects the most revenue.`, impact: 'High' }] : []),
      { title: 'Send a win-back offer', detail: `${high} customers are at high risk. A 20% offer valid for 14 days works well for those absent 90+ days.`, impact: 'High' },
      { title: 'Nudge medium-risk customers', detail: `${dist[1].count} customers are drifting. A booking reminder after their usual gap keeps them on track.`, impact: 'Medium' },
    ],
    model: { name: 'Recency-vs-usual-gap logistic score', trainedOn: 'Visit history per customer', note: 'Probability that a customer does not return in the next 30 days.' },
  }
}

export function demand(d) {
  const live = d.appointments.filter((a) => a.status !== 'Cancelled'), today = iso(Date.now())
  const perDay = {}; live.forEach((a) => { perDay[a.date] = (perDay[a.date] ?? 0) + 1 })
  const past = Object.keys(perDay).filter((k) => k < today), overall = avg(past.map((k) => perDay[k])) || 1
  const dowAvg = DOW.map((_, i) => { const v = past.filter((k) => dowOf(k) === i).map((k) => perDay[k]); return v.length ? 0.5 * avg(v) + 0.5 * overall : overall })
  const expect = (k) => Math.max(perDay[k] ?? 0, round(dowAvg[dowOf(k)]))
  const series = []
  for (let i = -13; i <= 14; i++) { const k = iso(Date.now() + i * DAY); series.push(i <= 0 ? { date: k, label: lab(k), actual: perDay[k] ?? 0 } : { date: k, label: lab(k), expected: expect(k), booked: perDay[k] ?? 0 }) }
  const next = series.filter((p) => p.expected !== undefined)
  const perBranch = d.branches.map((b) => {
    const bl = live.filter((a) => a.branchId === b.id), pd = {}; bl.forEach((a) => { pd[a.date] = (pd[a.date] ?? 0) + 1 })
    const pk = Object.keys(pd).filter((k) => k < today), ov = avg(pk.map((k) => pd[k])) || 0.5
    return { name: b.name, expected7: sum(Array.from({ length: 7 }, (_, i) => { const k = iso(Date.now() + (i + 1) * DAY); return Math.max(pd[k] ?? 0, round(ov)) })) }
  })
  const half = iso(Date.now() - 6 * DAY), svc = {}
  live.filter((a) => a.date <= today).forEach((a) => { const s = (svc[a.service] ??= { service: a.service, bookings: 0, recent: 0, earlier: 0 }); s.bookings++; a.date >= half ? s.recent++ : s.earlier++ })
  const total = sum(Object.values(svc).map((s) => s.bookings)) || 1
  const byService = Object.values(svc).sort((a, b) => b.bookings - a.bookings).map((s) => ({ service: s.service, bookings: s.bookings, share: Math.round((s.bookings / total) * 100), trend: s.earlier ? Math.round(((s.recent - s.earlier) / s.earlier) * 100) : 0 }))
  const peak = DOW[dowAvg.indexOf(Math.max(...dowAvg))]
  return {
    expectedNext7: sum(next.slice(0, 7).map((p) => p.expected)), expectedNext14: sum(next.map((p) => p.expected)), bookedNext7: sum(next.slice(0, 7).map((p) => p.booked)),
    series, byBranch: perBranch, byService, peakDay: peak,
    insights: [`${peak} is the busiest day, so schedule your strongest staff then.`, byService[0] ? `${byService[0].service} leads with ${byService[0].share}% of bookings.` : 'No bookings yet.', `${sum(next.slice(0, 7).map((p) => p.booked))} of the ${sum(next.slice(0, 7).map((p) => p.expected))} expected bookings next week are already scheduled.`],
    model: { name: 'Weekday average blended with overall average', trainedOn: 'Non-cancelled appointments', note: 'Never predicts fewer than already booked.' },
  }
}
