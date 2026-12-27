import { useTrace } from '../ui/useTrace'

export default function TraceView({ id, version }: { id: number; version: string }) {
  const { trace, error } = useTrace(id, version)
  if (error) return <p className="pb-3 text-sm text-problem">{error}</p>
  if (!trace) return <p className="pb-3 text-sm text-muted">Loading trace…</p>
  const { verdict, step, check } = trace.diagnosis
  return (
    <>
    <div className="mb-2 rounded-[10px] bg-foil p-3 text-sm">
      <p className="font-semibold">{verdict}</p>
      <p className="text-muted">Stopped at {step}. Next: {check}</p>
    </div>
    <ol className="mb-3 space-y-1 rounded-[10px] bg-foil p-3 font-mono text-[0.875rem]">
      {trace.events.map((event) => (
        <li key={event.id}>
          <div className="flex gap-3">
            <span className="w-12 shrink-0 text-muted">turn {event.turn}</span>
            <span className="flex-1">{event.step}</span>
            <span className="tabular-nums">{event.ms > 0 && `${event.ms} ms`}</span>
            <span className={`w-12 text-right font-bold ${event.ok ? 'text-taken' : 'text-problem'}`}>{event.ok ? 'ok' : 'failed'}</span>
          </div>
          {event.detail && <p className="break-all pl-15 text-muted">{event.detail}</p>}
        </li>
      ))}
    </ol>
    </>
  )
}
