<<<<<<< HEAD
import { Link } from 'react-router-dom'
import { Network } from 'lucide-react'
// Brand: "Branch" in the text colour, "_IQ" in teal.
export default function Logo({ dark = false, to = '/', iconOnly = false }) {
  return (
    <Link to={to} className="inline-flex items-center gap-2.5" aria-label="Branch_IQ">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-[#0F766E] to-[#115E59] text-white"><Network size={18} /></span>
      {!iconOnly && (
        <span className={`text-lg font-bold tracking-tight ${dark ? 'text-white' : 'text-ink'}`}>
          Branch<span className={dark ? 'text-[#2DD4BF]' : 'text-[#0EA5A4]'}>_IQ</span>
=======
﻿import { Link } from 'react-router-dom'

export default function Logo({ dark = false, to = '/', iconOnly = false }) {
  return (
    <Link to={to} className="inline-flex items-center gap-2.5 group">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-[#0D9488] to-[#0B1E3D] text-white shadow-sm ring-1 ring-white/10">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="5" r="2.2" />
          <circle cx="6" cy="18" r="2.2" />
          <circle cx="18" cy="18" r="2.2" />
          <path d="M12 7.2V12m0 0-4.8 4.2M12 12l4.8 4.2" />
        </svg>
      </span>
      {!iconOnly && (
        <span className={`text-lg font-bold tracking-tight ${dark ? 'text-white' : 'text-ink'}`}>
          Branch<span className="text-secondary">_IQ</span>
>>>>>>> origin/main
        </span>
      )}
    </Link>
  )
}
