// Frontend-only permissions for demonstration. Real authorization is enforced by the backend later.
export const PERMISSIONS = [
  { key: 'branches.view', label: 'View assigned branches' },
  { key: 'sales.view', label: 'View branch sales' },
  { key: 'appointments.manage', label: 'Manage appointments' },
  { key: 'customers.manage', label: 'Manage customers' },
  { key: 'inventory.manage', label: 'Manage inventory' },
  { key: 'employees.view', label: 'View employees' },
  { key: 'analytics.view', label: 'Branch analytics' },
  { key: 'ai.use', label: 'Use AI agents' },
  { key: 'reports.generate', label: 'Generate branch reports' },
  { key: 'users.invite', label: 'Invite users' },
  { key: 'finance.confidential', label: 'Confidential finance (customer spending, revenue-at-risk)' },
]
export const MANAGER_DEFAULT = PERMISSIONS.map((p) => p.key).filter((k) => !['users.invite', 'finance.confidential'].includes(k))
export const FRANCHISE_OWNER_DEFAULT = PERMISSIONS.map((p) => p.key).filter((k) => k !== 'finance.confidential')
export const STAFF_DEFAULT = ['appointments.manage', 'customers.manage', 'inventory.manage', 'ai.use']
// Staff can never hold these (the server enforces the same list).
export const STAFF_FORBIDDEN = ['sales.view', 'employees.view', 'analytics.view', 'branches.view', 'reports.generate', 'users.invite', 'finance.confidential']

export function hasPermission(user, perm) {
  if (!perm || user?.role === 'OWNER') return true
  if (user?.role === 'FRANCHISE_OWNER') return FRANCHISE_OWNER_DEFAULT.includes(perm)
  return (user?.permissions ?? (user?.role === 'STAFF' ? STAFF_DEFAULT : user?.role === 'FRANCHISE_OWNER' ? FRANCHISE_OWNER_DEFAULT : MANAGER_DEFAULT)).includes(perm)
}
