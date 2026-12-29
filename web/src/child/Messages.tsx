import { ChevronRight } from 'lucide-react'

import type { Call } from '../api'
import Bubble from '../ui/Bubble'
import { callState, STATE_LABELS } from '../ui/callState'
import { clock, dayName } from '../ui/format'
import CallbackNote from './CallbackNote'

/** What was said, newest first. `brief` keeps each to two lines; the full list is headed by day. */
export default function Messages({ calls, now, brief, onOpen }: { calls: Call[]; now: Date; brief?: boolean; onOpen: (id: number) => void }) {
  if (calls.length === 0) return <p className="text-[0.875rem] text-muted">Nothing yet. It shows here after a call.</p>
  return (
    <ul className="divide-y divide-line" aria-live="polite">
      {calls.map((call, index) => (
        <li key={call.id}>
          {!brief && call.date !== calls[index - 1]?.date && <h3 className="pt-3 text-[0.8125rem] font-medium text-muted">{dayName(call.date)}</h3>}
          <button type="button" onClick={() => onOpen(call.id)} className="flex min-h-12 w-full cursor-pointer items-center gap-3 rounded-lg py-2 text-left hover:bg-page">
            <Bubble state={callState(call)} className="size-5 self-start mt-0.5" />
            <span className="min-w-0 flex-1">
              <span className={`leading-snug text-pretty wrap-break-word ${brief ? 'line-clamp-2' : 'block'}`}>{!brief && callState(call) === 'unanswered' ? STATE_LABELS.unanswered : call.message}</span>
              <CallbackNote call={call} now={now} />
              {brief && (
                <span className="block text-[0.875rem] leading-snug text-muted tabular-nums">
                  <span className="sr-only">{STATE_LABELS[callState(call)]}. </span>
                  {dayName(call.date)}, {clock(call.dose_time)}
                </span>
              )}
            </span>
            {/* in the full list the time sits at the row's end, one column to read down */}
            {!brief && <span className="shrink-0 self-center text-[0.875rem] text-muted tabular-nums">{clock(call.dose_time)}</span>}
            {!brief && <ChevronRight size={16} className="shrink-0 self-center text-muted" aria-hidden />}
          </button>
        </li>
      ))}
    </ul>
  )
}
