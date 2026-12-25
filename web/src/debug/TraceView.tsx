import { useTrace } from '../ui/useTrace'

export default function TraceView({ id, version }: { id: number; version: string }) {
  const { trace, error } = useTrace(id, version)
  if (error) return <p className="pb-3 text-sm text-problem">{error}</p>
  if (!trace) return <p className="pb-3 text-sm text-muted">Loading trace…</p>
  if (trace.events.length === 0) return <p className="pb-3 text-sm text-muted">No events recorded.</p>
  return (
    <ol className="mb-3 space-y-1 rounded-xl bg-canvas p-3 font-mono text-xs">
      {trace.events.map((event) => (
        <li key={event.id}>
          <div className="flex gap-3">
            <span className="w-12 shrink-0 text-muted">turn {event.turn}</span>
            <span className="flex-1">{event.step}</span>
            <span className="tabular-nums">{event.ms} ms</span>
            <span className={`w-12 text-right font-bold ${event.ok ? 'text-taken' : 'text-problem'}`}>{event.ok ? 'ok' : 'failed'}</span>
          </div>
          {event.detail && <p className="break-all pl-15 text-muted">{event.detail}</p>}
        </li>
      ))}
    </ol>
  )
}
