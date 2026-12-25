import type { StepStats } from '../api'

/** One row per step; the bar shows p50 (solid) and p95 (pale) against the slowest p95. */
export default function StepTable({ steps }: { steps: StepStats[] }) {
  if (steps.length === 0) return <p className="text-muted">No events yet.</p>
  const slowest = Math.max(1, ...steps.map((step) => step.p95_ms))
  const width = (ms: number) => `${Math.min(100, (ms / slowest) * 100)}%`

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-right text-xs sm:text-sm tabular-nums">
        <thead className="text-muted">
          <tr>
            {['Step', 'Count', 'Errors', 'p50', 'p95', 'Max'].map((head, index) => (
              <th key={head} scope="col" className={`py-1 font-semibold ${index === 0 ? 'text-left' : 'pl-2'}`}>
                {head}
              </th>
            ))}
          </tr>
        </thead>
        {steps.map((step) => (
          <tbody key={step.step} className="border-t border-line">
            <tr>
              <th scope="row" className="pt-2 text-left font-mono font-semibold">
                {step.step}
              </th>
              <td className="pl-2 pt-2">{step.count}</td>
              <td className={`pl-2 pt-2 ${step.errors ? 'font-bold text-problem' : ''}`}>{step.errors}</td>
              <td className="pl-2 pt-2">{step.p50_ms}</td>
              <td className="pl-2 pt-2">{step.p95_ms}</td>
              <td className="pl-2 pt-2">{step.max_ms}</td>
            </tr>
            <tr aria-hidden>
              <td colSpan={6} className="pb-2 pt-1">
                <div className="relative h-2 overflow-hidden rounded-full bg-canvas">
                  <div className="absolute inset-y-0 left-0 bg-brand-soft" style={{ width: width(step.p95_ms) }} />
                  <div className="absolute inset-y-0 left-0 bg-brand" style={{ width: width(step.p50_ms) }} />
                </div>
              </td>
            </tr>
          </tbody>
        ))}
      </table>
    </div>
  )
}
