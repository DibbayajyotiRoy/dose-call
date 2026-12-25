import type { CallEvent } from '../api'

export default function RecentErrors({ errors }: { errors: CallEvent[] }) {
  if (errors.length === 0) return <p className="text-muted">No errors. All quiet.</p>
  return (
    <ul className="divide-y divide-line text-sm">
      {errors.map((event) => (
        <li key={event.id} className="py-2">
          <p className="font-mono font-semibold text-problem">
            {event.step} · {event.call_id === null ? 'no call' : `call ${event.call_id} turn ${event.turn}`} · {event.ms} ms
          </p>
          <p className="break-words">{event.detail}</p>
          <p className="text-muted tabular-nums">{event.created_at}</p>
        </li>
      ))}
    </ul>
  )
}
