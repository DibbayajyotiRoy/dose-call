import { ChevronRight } from 'lucide-react'

import type { Call, Setup } from '../api'
import Bubble from '../ui/Bubble'
import { moodLine, STATE_LABELS } from '../ui/callState'
import { clock } from '../ui/format'
import Sheet from '../ui/Sheet'
import { dayDoses, longDay } from './week'

interface Props {
  setup: Setup
  calls: Call[]
  now: Date
  date: Date
  onOpen: (id: number) => void
  onClose: () => void
}

/** One day of the strip, dose by dose. */
export default function DaySheet({ setup, calls, now, date, onOpen, onClose }: Props) {
  const doses = dayDoses(setup, calls, now, date).filter((dose) => dose.state)
  return (
    <Sheet title={longDay(date)} onClose={onClose}>
      {doses.length === 0 ? (
        <p className="text-muted">No calls.</p>
      ) : (
        <ul className="divide-y divide-line">
          {doses.map((dose) => {
            const row = (
              <>
                <Bubble state={dose.state!} className="size-7" />
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-baseline gap-x-2">
                    <span className="font-semibold tabular-nums">{clock(dose.time)}</span>
                    <span className={`text-[0.875rem] ${dose.state === 'problem' ? 'font-medium text-problem' : 'text-muted'}`}>{STATE_LABELS[dose.state!]}</span>
                  </span>
                  <span className="block text-[0.875rem] text-muted wrap-break-word first-letter:uppercase">
                    {dose.other ? `Other call: ${dose.what}` : dose.what}
                    {dose.call && moodLine(dose.call) && ` · ${moodLine(dose.call)}`}
                  </span>
                </span>
              </>
            )
            return (
              <li key={dose.key}>
                {dose.call ? (
                  <button type="button" onClick={() => onOpen(dose.call!.id)} className="flex min-h-16 w-full cursor-pointer items-center gap-3 rounded-lg py-2 text-left hover:bg-page">
                    {row}
                    <ChevronRight size={18} className="shrink-0 text-muted" aria-hidden />
                  </button>
                ) : (
                  <div className="flex min-h-16 items-center gap-3 py-2">{row}</div>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </Sheet>
  )
}
