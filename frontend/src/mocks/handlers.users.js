import { loadDb, saveDb } from './db'
import { uid } from '../utils/id'
import { wait, fail, safeUser, requireOutletOwner } from './util'
import { MANAGER_DEFAULT, FRANCHISE_OWNER_DEFAULT } from '../config/permissions'

const token = () => uid('inv') + uid('t')
// Keep each branch's managerId consistent with a manager's assignments.
function syncBranchManagers(db, userId, businessId, branchIds) {
  for (const b of db.branches.filter((x) => x.businessId === businessId)) {
    if (b.managerId === userId && !branchIds.includes(b.id)) b.managerId = null
    if (branchIds.includes(b.id) && !b.managerId) b.managerId = userId
  }
}
const pendingRow = (i) => ({ id: i.id, name: i.name, email: i.email, phone: i.phone, role: i.role ?? 'MANAGER', branchIds: i.branchIds, permissions: i.permissions, status: 'Invited', lastLogin: null, inviteToken: i.token })

export const userHandlers = {
  'GET /users': async () => {
    await wait(350)
    const db = loadDb(), o = requireOutletOwner(db)
    let users = db.users.filter((u) => u.businessId === o.businessId)
    let invitations = db.invitations.filter((i) => i.businessId === o.businessId && i.status === 'Pending')
    let branches = db.branches.filter((b) => b.businessId === o.businessId)
    if (o.role === 'FRANCHISE_OWNER') {
      users = users.filter((u) => !['OWNER', 'FRANCHISE_OWNER'].includes(u.role) && u.branchIds?.length && u.branchIds.every((id) => o.branchIds.includes(id)))
      invitations = invitations.filter((i) => i.role !== 'FRANCHISE_OWNER' && i.branchIds.every((id) => o.branchIds.includes(id)))
      branches = branches.filter((b) => o.branchIds.includes(b.id))
    }
    users = users.map((u) => ({ ...safeUser(u), permissions: u.role === 'MANAGER' ? u.permissions ?? MANAGER_DEFAULT : u.role === 'FRANCHISE_OWNER' ? u.permissions ?? FRANCHISE_OWNER_DEFAULT : undefined }))
    const invites = invitations.map(pendingRow)
    return { users: [...users, ...invites], branches: branches.map((b) => ({ id: b.id, name: b.name })) }
  },

  'POST /users/invite': async (p) => {
    await wait(500)
    const db = loadDb(), o = requireOutletOwner(db), email = p.email.trim().toLowerCase()
    if (o.role === 'FRANCHISE_OWNER' && p.role === 'FRANCHISE_OWNER') throw fail(403, 'Only the business owner can invite another franchise owner.')
    if (db.users.some((u) => u.businessId === o.businessId && u.email.toLowerCase() === email) || db.invitations.some((i) => i.businessId === o.businessId && i.status === 'Pending' && i.email === email))
      throw fail(409, 'This email already belongs to your team or has a pending invitation.')
    const valid = db.branches.filter((b) => b.businessId === o.businessId).map((b) => b.id)
    if (!p.branchIds?.length || p.branchIds.some((id) => !valid.includes(id))) throw fail(400, 'Select at least one of your branches.')
    if (o.role === 'FRANCHISE_OWNER' && p.branchIds.some((id) => !o.branchIds.includes(id))) throw fail(403, 'You can invite users only to your franchise outlets.')
    const role = p.role ?? 'MANAGER'
    const permissions = (p.permissions ?? (role === 'FRANCHISE_OWNER' ? FRANCHISE_OWNER_DEFAULT : MANAGER_DEFAULT)).filter((permission) => role !== 'FRANCHISE_OWNER' || permission !== 'finance.confidential')
    const inv = { id: uid('inv'), token: token(), businessId: o.businessId, invitedBy: o.id, name: p.name.trim(), email, phone: p.phone ?? '', role, branchIds: p.branchIds, permissions, status: 'Pending', createdAt: new Date().toISOString() }
    db.invitations.push(inv); saveDb(db)
    return pendingRow(inv)
  },

  'PATCH /users/:id': async (p, { params }) => {
    await wait(400)
    const db = loadDb(), o = requireOutletOwner(db)
    const inv = db.invitations.find((i) => i.id === params.id && i.businessId === o.businessId && i.status === 'Pending')
    const target = inv ?? db.users.find((u) => u.id === params.id && u.businessId === o.businessId)
    if (!target) throw fail(404, 'User not found in your business.')
    if (o.role === 'FRANCHISE_OWNER' && (!inv && ['OWNER', 'FRANCHISE_OWNER'].includes(target.role) || inv && (inv.role === 'FRANCHISE_OWNER' || !inv.branchIds.every((id) => o.branchIds.includes(id))))) throw fail(403, 'Franchise owners can manage only their outlet teams.')
    if (target.role === 'OWNER') throw fail(403, 'The owner account cannot be changed here.')
    if (!inv && o.role === 'FRANCHISE_OWNER' && (!target.branchIds?.length || !target.branchIds.every((id) => o.branchIds.includes(id)))) throw fail(403, 'This team member has access outside your franchise.')
    if (p.branchIds) {
      const valid = db.branches.filter((b) => b.businessId === o.businessId).map((b) => b.id)
      if (!p.branchIds.length || p.branchIds.some((id) => !valid.includes(id))) throw fail(400, 'Select at least one of your branches.')
      if (o.role === 'FRANCHISE_OWNER' && p.branchIds.some((id) => !o.branchIds.includes(id))) throw fail(403, 'You can assign users only to your franchise outlets.')
      target.branchIds = p.branchIds
    }
    if (p.name) target.name = p.name.trim()
    if (p.phone !== undefined) target.phone = p.phone
    if (p.monthlySalary !== undefined) target.monthlySalary = Number(p.monthlySalary)
    if (p.payrollAmount !== undefined) target.payrollAmount = Number(p.payrollAmount)
    if (p.permissions) target.permissions = o.role === 'FRANCHISE_OWNER' ? p.permissions.filter((permission) => permission !== 'finance.confidential') : p.permissions
    if (p.status && !inv) target.status = p.status
    if (!inv && target.role === 'MANAGER') syncBranchManagers(db, target.id, o.businessId, target.status === 'Active' ? target.branchIds : [])
    saveDb(db)
    return inv ? pendingRow(inv) : safeUser(target)
  },

  'DELETE /users/:id': async (_b, { params }) => {
    await wait(400)
    const db = loadDb(), o = requireOutletOwner(db)
    const inv = db.invitations.find((i) => i.id === params.id && i.businessId === o.businessId)
    if (inv) {
      if (o.role === 'FRANCHISE_OWNER' && (inv.role === 'FRANCHISE_OWNER' || !inv.branchIds.every((id) => o.branchIds.includes(id)))) throw fail(403, 'Franchise owners can manage only their outlet teams.')
      inv.status = 'Revoked'; saveDb(db); return { removed: true }
    }
    const u = db.users.find((x) => x.id === params.id && x.businessId === o.businessId)
    if (!u) throw fail(404, 'User not found in your business.')
    if (o.role === 'FRANCHISE_OWNER' && (['OWNER', 'FRANCHISE_OWNER'].includes(u.role) || !u.branchIds?.length || !u.branchIds.every((id) => o.branchIds.includes(id)))) throw fail(403, 'Franchise owners can manage only their outlet teams.')
    if (u.role === 'OWNER') throw fail(403, 'The owner cannot be removed.')
    db.users = db.users.filter((x) => x.id !== u.id)
    syncBranchManagers(db, u.id, o.businessId, [])
    saveDb(db)
    return { removed: true }
  },

  'GET /invitations/:token': async (_b, { params }) => {
    await wait(300)
    const db = loadDb(), i = db.invitations.find((x) => x.token === params.token)
    if (!i || i.status !== 'Pending') throw fail(404, 'This invitation is invalid, already used, or has been revoked.')
    const biz = db.businesses.find((b) => b.businessId === i.businessId)
    return { businessId: i.businessId, businessName: biz?.name, name: i.name, email: i.email, branchNames: db.branches.filter((b) => i.branchIds.includes(b.id)).map((b) => b.name) }
  },

  'POST /invitations/:token/accept': async ({ password }, { params }) => {
    await wait(600)
    const db = loadDb(), i = db.invitations.find((x) => x.token === params.token)
    if (!i || i.status !== 'Pending') throw fail(404, 'This invitation is invalid, already used, or has been revoked.')
    if (!password || password.length < 8) throw fail(400, 'Password must be at least 8 characters.')
    const role = i.role ?? 'MANAGER', monthlySalary = role === 'FRANCHISE_OWNER' ? 50000 : role === 'MANAGER' ? 39000 : 24000
    const user = { id: uid('usr'), businessId: i.businessId, name: i.name, email: i.email, phone: i.phone, password, role, monthlySalary, payrollAmount: monthlySalary, branchIds: i.branchIds, permissions: i.permissions, status: 'Active', lastLogin: null }
    db.users.push(user); i.status = 'Accepted'
    if (role === 'MANAGER') syncBranchManagers(db, user.id, i.businessId, i.branchIds)
    saveDb(db)
    return { businessId: i.businessId, email: i.email }
  },
}
