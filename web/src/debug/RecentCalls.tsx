import { ChevronDown } from 'lucide-react'
import { useState } from 'react'

import type { Call } from '../api'
import { callState } from '../ui/callState'
import OutcomeTag from '../ui/OutcomeTag'
import TraceView from './TraceView'

/** Each call unfolds its trace; `?call=<id>` in the URL opens one directly. */
export default function RecentCalls({ calls }: { calls: Call[] }) {
  const [openId, setOpenId] = useState(() => Number(new URLSearchParams(window.location.search).get('call')))
  if (calls.length === 0) return <p className="text-muted">No calls yet.</p>
  return (
    <ul className="divide-y divide-line">
      {calls.map((call) => {
        const open = call.id === openId
        return (
          <li key={call.id}>
            <button type="button" aria-expanded={open} onClick={() => setOpenId(open ? 0 : call.id)} className="flex min-h-14 w-full cursor-pointer items-center gap-3 py-2 text-left text-sm">
              <span className="min-w-0 flex-1">
                <span className="block font-semibold tabular-nums">
                  Call {call.id} · {call.date} {call.dose_time}
                </span>
                <span className="block truncate text-muted">{call.message ?? call.medicines}</span>
              </span>
              <OutcomeTag state={callState(call)} />
              <ChevronDown size={18} className={`shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} aria-hidden />
            </button>
            {open && <TraceView id={call.id} version={call.status} />}
          </li>
        )
      })}
    </ul>
  )
}
