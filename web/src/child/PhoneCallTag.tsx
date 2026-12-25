import { Phone } from 'lucide-react'

import type { Call } from '../api'

/** A small muted mark on calls that rang the parent's phone; browser calls get no mark. */
export default function PhoneCallTag({ channel }: { channel: Call['channel'] }) {
  if (channel !== 'phone') return null
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-muted">
      <Phone size={14} className="shrink-0" aria-hidden />
      Phone call
    </span>
  )
}
