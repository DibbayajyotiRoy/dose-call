import { ChevronDown } from 'lucide-react'

import type { CallEvent } from '../api'
import { seconds } from '../ui/format'

const STEPS = [
  { step: 'stt_final', label: 'Heard in' },
  { step: 'llm', label: 'Thought for' },
  { step: 'tts_first', label: 'Started speaking after' },
]

/** How long the assistant took on each reply. The greeting is prepared while ringing, so it is left out. */
export default function TurnSpeeds({ events }: { events: CallEvent[] }) {
  const turns = [...new Set(events.map((event) => event.turn))]
    .filter((turn) => turn > 0)
    .sort((a, b) => a - b)
    .map((turn) => {
      const rows = events.filter((event) => event.turn === turn)
      // a parent who pauses and goes on has two of each step: the last is the one they felt
      const last = (step: string) => rows.findLast((event) => event.step === step && event.ok)
      return {
        turn,
        total: last('turn_total')?.ms,
        parts: STEPS.flatMap(({ step, label }) => {
          const event = last(step)
          return event ? [{ label, ms: event.ms }] : []
        }),
        failed: rows.some((event) => !event.ok),
      }
    })
    .filter((turn) => turn.total !== undefined || turn.parts.length > 0 || turn.failed)

  if (turns.length === 0) return null

  return (
    <section aria-label="How fast it answered" className="border-t border-line pt-1">
      <details className="group">
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 rounded-lg text-[0.9375rem] font-medium [&::-webkit-details-marker]:hidden">
        How fast it answered
        <ChevronDown size={18} className="text-muted group-open:rotate-180" aria-hidden />
      </summary>
      <ul className="divide-y divide-line">
        {turns.map(({ turn, total, parts, failed }) => (
          <li key={turn} className="py-3">
            <div className="flex justify-between gap-3 font-medium">
              <span>Reply {turn}</span>
              {total !== undefined && <span className="tabular-nums">Total {seconds(total)}</span>}
            </div>
            <dl className="text-[0.875rem] text-muted tabular-nums">
              {parts.map(({ label, ms }) => (
                <div key={label} className="flex justify-between gap-3">
                  <dt>{label}</dt>
                  <dd>{seconds(ms)}</dd>
                </div>
              ))}
            </dl>
            {failed && <p className="font-medium text-problem">Something went wrong on this reply.</p>}
          </li>
        ))}
      </ul>
      </details>
    </section>
  )
}
