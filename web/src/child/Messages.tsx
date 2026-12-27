import type { Call } from '../api'
import Bubble from '../ui/Bubble'
import { callState, STATE_LABELS } from '../ui/callState'
import { clock, dayName } from '../ui/format'
import CallbackNote from './CallbackNote'
import PhoneCallTag from './PhoneCallTag'

/** What was said, newest first. `brief` keeps each to two lines. */
export default function Messages({ calls, now, brief, onOpen }: { calls: Call[]; now: Date; brief?: boolean; onOpen: (id: number) => void }) {
  if (calls.length === 0) return <p className="text-muted">Nothing yet. It shows here after a call.</p>
  return (
    <ul className="divide-y divide-line border-y border-line" aria-live="polite">
      {calls.map((call) => (
        <li key={call.id}>
          <button type="button" onClick={() => onOpen(call.id)} className="flex w-full cursor-pointer gap-2 py-2 text-left hover:bg-foil">
            <Bubble state={callState(call)} className="mt-0.5 size-5" />
            <span className="min-w-0 flex-1">
              <span className={`leading-snug text-pretty wrap-break-word ${brief ? 'line-clamp-2' : 'block'}`}>{call.message}</span>
              <CallbackNote call={call} now={now} />
              <span className="block text-[0.875rem] leading-snug text-muted tabular-nums">
                <span className="sr-only">{STATE_LABELS[callState(call)]}. </span>
                {dayName(call.date)}, {clock(call.dose_time)} {call.channel === 'phone' && '· '}
                <PhoneCallTag channel={call.channel} />
              </span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}
