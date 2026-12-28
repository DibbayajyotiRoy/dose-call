import { useState } from 'react'

import type { Call, Setup } from '../api'
import Bubble from '../ui/Bubble'
import { STATE_LABELS, type TagState } from '../ui/callState'
import { clock, dateKey, daysAgo, shortClock } from '../ui/format'
import { dayDoses, dueAt, longDay, scheduleTimes, type Dose } from './week'

interface Props {
  setup: Setup
  now: Date
  calls: Call[]
  onDay: (date: Date) => void
}

// what goes without saying: the tick and the empty ring are not explained
const LEGEND: TagState[] = ['not_yet', 'problem', 'unanswered', 'ended_early', 'calling', 'none', 'starts_tomorrow']

/** The week as a schedule: a row a dose time, a column a day. Tapping a day opens it. */
export default function WeekStrip({ setup, now, calls, onDay }: Props) {
  const times = scheduleTimes(setup)
  const days = Array.from({ length: 7 }, (_, i) => {
    const date = daysAgo(6 - i)
    return { date, today: i === 6, doses: dayDoses(setup, calls, now, date) }
  })
  const hasOthers = days.some((day) => day.doses.some((dose) => dose.other))
  const shown = new Set(days.flatMap((day) => day.doses.map((dose) => dose.state)))
  const legend = LEGEND.filter((state) => shown.has(state))
  // labels and marks share these heights, which is what keeps the rows level
  const row = `flex items-center ${times.length > 4 ? 'h-7 max-lg:[@media(max-height:760px)]:h-6 lg:h-9' : 'h-9 lg:h-11'}`

  return (
    <>
      <div className="flex">
        <div className="shrink-0 pt-12 pr-1 pl-1 text-[0.875rem] lg:w-52 lg:pr-3">
          {times.map((time) => (
            <p key={time} className={`${row} gap-2 whitespace-nowrap`}>
              <span className="font-medium tabular-nums lg:w-[4.25rem] lg:shrink-0">{shortClock(time)}</span>
              <span className="hidden min-w-0 truncate text-muted first-letter:uppercase lg:block">{dueAt(setup, time)}</span>
            </p>
          ))}
          {hasOthers && <p className={`${row} text-muted`}>Other</p>}
        </div>
        <ol className="grid min-w-0 flex-1 grid-cols-7">
          {days.map(({ date, today, doses }) => {
            const others = doses.filter((dose) => dose.other)
            const latest = others.at(-1)
            const said = doses.filter((dose) => dose.state).map((dose) => `${clock(dose.time)} ${STATE_LABELS[dose.state!]}`)
            const opens = today || doses.some((dose) => dose.call)
            const column = (
              <>
                <span className="flex h-12 flex-col items-center justify-center leading-tight">
                  <span className="text-[0.875rem] text-muted">{today ? 'Today' : date.toLocaleDateString(undefined, { weekday: 'short' })}</span>
                  <span className="font-medium tabular-nums">{date.getDate()}</span>
                </span>
                {times.map((time) => (
                  <span key={time} className={`${row} justify-center`}>
                    <Mark dose={doses.find((dose) => !dose.other && dose.time === time)!} />
                  </span>
                ))}
                {hasOthers && (
                  <span className={`${row} justify-center gap-0.5`}>
                    {latest && <Mark key={latest.key} dose={latest} />}
                    {others.length > 1 && <span className="text-[0.875rem] text-muted">+{others.length - 1}</span>}
                  </span>
                )}
              </>
            )
            const style = `flex w-full flex-col rounded-[10px] ${today ? 'bg-foil' : ''}`
            return (
              <li key={dateKey(date)} className="flex min-w-0" aria-current={today ? 'date' : undefined}>
                {opens ? (
                  <button type="button" onClick={() => onDay(date)} aria-label={`${longDay(date)}. ${said.join(', ') || 'No calls'}`} className={`${style} cursor-pointer transition-colors duration-150 ${today ? '' : 'hover:bg-page'}`}>
                    {column}
                  </button>
                ) : (
                  <div className={style}>
                    {column}
                    <span className="sr-only">No calls</span>
                  </div>
                )}
              </li>
            )
          })}
        </ol>
      </div>
      {legend.length > 0 && (
        <ul aria-label="What the marks mean" className="mt-2 flex flex-wrap gap-x-3 px-1 text-[0.875rem] leading-snug text-muted">
          {legend.map((state) => (
            <li key={state} className="flex items-center gap-1.5">
              <Bubble state={state} className="size-3.5" />
              {STATE_LABELS[state]}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

/** A dose's bubble. It pops when it turns to taken while on screen. */
function Mark({ dose }: { dose: Dose }) {
  const [first] = useState(dose.state)
  if (!dose.state) return <span aria-hidden className="size-1 rounded-full bg-edge/60" />
  return <Bubble key={dose.state} state={dose.state} className={`size-5 lg:size-6 ${dose.state === 'taken' && first !== 'taken' ? 'pop' : ''}`} />
}
