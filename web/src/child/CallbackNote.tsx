import { PhoneForwarded } from 'lucide-react'

import type { Call } from '../api'
import { clock, parseStamp } from '../ui/format'

/** "Calling again at 12:22 PM", while that time is still ahead. */
export default function CallbackNote({ call, now }: { call: Call; now: Date }) {
  if (!call.callback_at) return null
  const at = parseStamp(call.callback_at)
  if (at <= now) return null
  return (
    <span className="flex items-center gap-1.5 text-sm font-semibold text-brand-strong tabular-nums">
      <PhoneForwarded size={14} className="shrink-0" aria-hidden />
      Calling again at {clock(at.toTimeString().slice(0, 5))}
    </span>
  )
}
