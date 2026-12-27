import { useState } from 'react'

import type { Call, Setup } from '../api'
import Bubble from '../ui/Bubble'
import { STATE_LABELS, type TagState } from '../ui/callState'
import { clock, dateKey, daysAgo } from '../ui/format'
import { dayDoses, longDay, scheduleTimes, type Dose } from './week'

interface Props {
  setup: Setup
  now: Date
  calls: Call[]
  onDay: (date: Date) => void
}

const LEGEND: TagState[] = ['taken', 'not_yet', 'problem', 'unanswered', 'upcoming']
const SHOWN_OTHERS = 2

/** The week as a medicine strip: a column a day, a bubble a dose. Tapping a day opens it. */
export default function WeekStrip({ setup, now, calls, onDay }: Props) {
  const times = scheduleTimes(setup)

  return (
    <div className="sm:-mx-2 sm:rounded-xl sm:bg-foil sm:p-1">
      <ol className="grid grid-cols-7">
        {Array.from({ length: 7 }, (_, i) => {
          const date = daysAgo(6 - i)
          const today = i === 6
          const doses = dayDoses(setup, calls, now, date)
          const others = doses.filter((dose) => dose.other)
          const shown = [...doses.filter((dose) => !dose.other), ...others.slice(-SHOWN_OTHERS)]
          const said = doses.filter((dose) => dose.state).map((dose) => `${clock(dose.time)} ${STATE_LABELS[dose.state!]}`)
          const opens = today || doses.some((dose) => dose.call)
          const column = (
            <>
              <span className="text-[min(0.875rem,4vw)] leading-tight text-muted">{today ? 'Today' : date.toLocaleDateString(undefined, { weekday: 'short' })}</span>
              <span className="mb-1 text-[min(1.0625rem,5vw)] font-bold leading-tight tabular-nums">{date.getDate()}</span>
              {/* many doses a day sit two abreast, so the strip stays short */}
              <span className={`grid justify-items-center gap-1 ${times.length > 3 ? 'grid-cols-2 gap-x-0.5' : 'lg:gap-3'}`}>
                {shown.map((dose) => (
                  <Mark key={dose.key} dose={dose} />
                ))}
              </span>
              {others.length > SHOWN_OTHERS && <span className="text-[0.875rem] leading-tight">+{others.length - SHOWN_OTHERS}</span>}
            </>
          )
          const style = `flex min-h-11 w-full flex-col items-center gap-1 rounded-[10px] py-1 ${today ? 'bg-foil sm:bg-white' : ''}`
          return (
            <li key={dateKey(date)} className="flex min-w-0" aria-current={today ? 'date' : undefined}>
              {opens ? (
                <button type="button" onClick={() => onDay(date)} aria-label={`${longDay(date)}. ${said.join(', ') || 'No calls'}`} className={`${style} cursor-pointer ${today ? '' : 'hover:bg-white/60'}`}>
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
      <ul aria-label="What the marks mean" className="mt-2 flex flex-wrap justify-between gap-x-2 text-[0.875rem] sm:mt-0 sm:justify-start sm:gap-x-3 sm:px-1 sm:pt-1 leading-snug">
        {LEGEND.map((state) => (
          <li key={state} className={`items-center gap-1 ${state === 'upcoming' ? 'hidden sm:flex' : 'flex'}`}>
            <Bubble state={state} className="size-3.5" />
            {STATE_LABELS[state]}
          </li>
        ))}
        {times.length > 0 && (
          <li className="hidden text-muted sm:block">
            {times.length > 3 ? 'In order' : 'Top down'}: {times.map((time) => clock(time).replace(':00', '')).join(', ')}
          </li>
        )}
      </ul>
    </div>
  )
}

/** A dose's bubble. It pops when it turns to taken while on screen. */
function Mark({ dose }: { dose: Dose }) {
  const [first] = useState(dose.state)
  if (!dose.state) return <span aria-hidden className="my-1.5 size-1.5 rounded-full bg-edge sm:my-2.5" />
  return <Bubble key={dose.state} state={dose.state} className={`size-[1.125rem] sm:size-5 lg:size-7 ${dose.state === 'taken' && first !== 'taken' ? 'pop' : ''}`} />
}
