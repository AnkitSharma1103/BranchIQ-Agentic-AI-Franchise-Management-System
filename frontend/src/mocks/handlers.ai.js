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
  return fn(scopedData(db, u, query?.branchId))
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
  'GET /analytics/forecast': analytics('forecast', forecastSales),
  'GET /analytics/segmentation': analytics('segmentation', segmentation, 350),
  'GET /analytics/churn': analytics('churn', churn),
  'GET /analytics/demand': analytics('demand', demand),
}
