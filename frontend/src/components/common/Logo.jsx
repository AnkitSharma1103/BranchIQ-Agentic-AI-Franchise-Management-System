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
        </span>
      )}
    </Link>
  )
}
