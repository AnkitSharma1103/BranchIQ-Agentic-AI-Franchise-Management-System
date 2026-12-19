import { createContext, useContext, useMemo } from 'react'
import { useAuthStore } from '../stores/authStore'
import { BUSINESS_TYPES } from '../config/businessTypes'
import { hasPermission, MANAGER_DEFAULT, FRANCHISE_OWNER_DEFAULT, STAFF_DEFAULT } from '../config/permissions'

const Ctx = createContext(null)

// Single source for "who is logged in, for which business, with which access".
export function BusinessProvider({ children }) {
  const session = useAuthStore((s) => s.session)
  const value = useMemo(() => {
    const fallback = session.user.role === 'FRANCHISE_OWNER' ? FRANCHISE_OWNER_DEFAULT : session.user.role === 'STAFF' ? STAFF_DEFAULT : MANAGER_DEFAULT
    const user = { ...session.user, permissions: session.user.role !== 'OWNER' ? session.user.role === 'FRANCHISE_OWNER' ? FRANCHISE_OWNER_DEFAULT : session.user.permissions ?? fallback : undefined }
    return {
      business: session.business, user, role: user.role, branches: session.branches, isOwner: user.role === 'OWNER',
      isFranchiseOwner: user.role === 'FRANCHISE_OWNER', canManageOutlets: ['OWNER', 'FRANCHISE_OWNER'].includes(user.role),
      cfg: BUSINESS_TYPES[session.business.type] ?? BUSINESS_TYPES.other, can: (perm) => hasPermission(user, perm),
    }
  }, [session])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
export const useBusiness = () => useContext(Ctx)
