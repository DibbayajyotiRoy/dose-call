import type { Call } from '../api'
import { clock, parseStamp } from '../ui/format'

/** "Calling again at 12:22 PM", while that time is still ahead. */
export default function CallbackNote({ call, now }: { call: Call; now: Date }) {
  if (!call.callback_at) return null
  const at = parseStamp(call.callback_at)
  if (at <= now) return null
  return (
    <span className="block text-[0.875rem] font-medium tabular-nums">
      Calling again at {clock(at.toTimeString().slice(0, 5))}
    </span>
  )
}
