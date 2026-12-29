import { Phone } from 'lucide-react'

import type { Call } from '../api'

/** A small muted mark on calls that rang the parent's phone; browser calls get no mark. */
export default function PhoneCallTag({ channel }: { channel: Call['channel'] }) {
  if (channel !== 'phone') return null
  return (
    <span className="inline-flex align-[-0.125em] text-muted" title="Phone call">
      <Phone size={14} aria-hidden />
      <span className="sr-only">Phone call</span>
    </span>
  )
}
