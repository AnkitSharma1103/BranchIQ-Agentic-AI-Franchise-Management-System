<<<<<<< HEAD
// Frontend guards improve navigation; the backend independently enforces the same permissions.
=======
// Frontend-only permissions for demonstration. Real authorization is enforced by the backend later.
>>>>>>> origin/main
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
<<<<<<< HEAD
  { key: 'finance.confidential', label: 'Confidential finance (customer spending, revenue-at-risk)' },
]
export const MANAGER_DEFAULT = PERMISSIONS.map((p) => p.key).filter((k) => !['users.invite', 'finance.confidential'].includes(k))
export const STAFF_DEFAULT = ['appointments.manage', 'customers.manage', 'inventory.manage', 'ai.use']
// Staff can never hold these (the server enforces the same list).
export const STAFF_FORBIDDEN = ['sales.view', 'employees.view', 'analytics.view', 'branches.view', 'reports.generate', 'users.invite', 'finance.confidential']

export function hasPermission(user, perm) {
  if (!perm || user?.role === 'OWNER') return true
  return (user?.permissions ?? (user?.role === 'STAFF' ? STAFF_DEFAULT : MANAGER_DEFAULT)).includes(perm)
=======
]
export const MANAGER_DEFAULT = PERMISSIONS.map((p) => p.key).filter((k) => k !== 'users.invite')

export function hasPermission(user, perm) {
  if (!perm || user?.role === 'OWNER' || user?.role === 'COMPANY_OWNER' || user?.role === 'FRANCHISE_OWNER') return true
  return (user?.permissions ?? MANAGER_DEFAULT).includes(perm)
>>>>>>> origin/main
}
