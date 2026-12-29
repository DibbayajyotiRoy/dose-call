import { useState } from 'react'

import type { Call, Setup } from '../api'
import Bubble from '../ui/Bubble'
import { STATE_LABELS, type TagState } from '../ui/callState'
import { clock, dateKey, daysAgo, shortClock } from '../ui/format'
import { dayDoses, dueAt, longDay, nextTime, scheduleTimes, type Dose } from './week'

interface Props {
  setup: Setup
  now: Date
  calls: Call[]
  willCall: boolean // false when stopped or there is no number: nothing is "next"
  onDay: (date: Date) => void
  onOpen: (id: number) => void // a count opens the latest call it counts
}

// the week's tally, which also says what the marks mean; "coming up" and "on now" go without saying
const TALLY: TagState[] = ['taken', 'not_yet', 'problem', 'unanswered', 'ended_early', 'none', 'starts_tomorrow']
const COUNTED: TagState[] = ['taken', 'not_yet', 'problem', 'unanswered', 'ended_early']

/** The week as a schedule: a row a dose time, a column a day. Tapping a day opens it. */
export default function WeekStrip({ setup, now, calls, willCall, onDay, onOpen }: Props) {
  const times = scheduleTimes(setup)
  const days = Array.from({ length: 7 }, (_, i) => {
    const date = daysAgo(6 - i)
    return { date, today: i === 6, doses: dayDoses(setup, calls, now, date) }
  })
  const hasOthers = days.some((day) => day.doses.some((dose) => dose.other))
  // never fewer than three rows, so going from one person to the next does not move the page
  const spare = Array.from({ length: Math.max(0, 3 - times.length - (hasOthers ? 1 : 0)) }, (_, i) => i)
  const states = days.flatMap((day) => day.doses.map((dose) => dose.state))
  const tally = TALLY.filter((state) => states.includes(state))
  const next = willCall ? nextTime(times, now) : undefined
  // labels and marks share these heights, which is what keeps the rows level
  const row = `flex items-center ${times.length > 4 ? 'h-7 max-lg:[@media(max-height:760px)]:h-6 lg:h-9' : 'h-9 lg:h-11 [@media(min-height:800px)]:h-11'}`

  return (
    <>
      <div className="flex">
        <div className="shrink-0 pt-12 pr-1 pl-1 text-[0.875rem] lg:w-52 lg:pr-3">
          {times.map((time) => (
            <p key={time} className={`${row} gap-2 whitespace-nowrap`}>
              <span className="flex flex-col font-medium leading-none tabular-nums lg:w-[4.25rem] lg:shrink-0">
                {shortClock(time)}
                {time === next?.time && <span className="mt-0.5 text-[0.6875rem] font-normal text-muted">{next.today ? 'next' : 'tomorrow'}</span>}
              </span>
              <span className="hidden min-w-0 truncate text-muted first-letter:uppercase lg:block">{dueAt(setup, time)}</span>
            </p>
          ))}
          {hasOthers && <p className={`${row} text-muted`}>Other</p>}
          {spare.map((i) => <p key={i} aria-hidden className={row} />)}
        </div>
        <ol className="grid min-w-0 flex-1 grid-cols-7">
          {days.map(({ date, today, doses }) => {
            const others = doses.filter((dose) => dose.other)
            const latest = others.at(-1)
            const said = doses.filter((dose) => dose.state).map((dose) => `${clock(dose.time)} ${STATE_LABELS[dose.state!]}`)
            const nextAt = today && next?.today ? next.time : ''
            if (nextAt) said.push(`Next call, ${clock(nextAt)}`)
            const opens = today || doses.some((dose) => dose.call)
            const column = (
              <>
                <span className="flex h-12 flex-col items-center justify-center leading-tight">
                  <span className="text-[0.875rem] text-muted">{today ? 'Today' : date.toLocaleDateString(undefined, { weekday: 'short' })}</span>
                  <span className="font-medium tabular-nums">{date.getDate()}</span>
                </span>
                {times.map((time) => (
                  <span key={time} className={`${row} justify-center`}>
                    <span {...(time === nextAt && { role: 'img', 'aria-label': `Next call, ${clock(time)}` })} className={`flex ${time === nextAt ? '*:border-2! *:border-ink!' : ''}`}>
                      <Mark dose={doses.find((dose) => !dose.other && dose.time === time)!} />
                    </span>
                  </span>
                ))}
                {hasOthers && (
                  <span className={`${row} justify-center gap-0.5`}>
                    {latest && <Mark key={latest.key} dose={latest} />}
                    {others.length > 1 && <span className="text-[0.875rem] text-muted">+{others.length - 1}</span>}
                  </span>
                )}
                {spare.map((i) => <span key={i} aria-hidden className={row} />)}
              </>
            )
            const style = `flex w-full flex-col rounded-[10px] ${today ? 'bg-foil' : ''}`
            return (
              <li key={dateKey(date)} className="flex min-w-0" aria-current={today ? 'date' : undefined}>
                {opens ? (
                  <button type="button" onClick={() => onDay(date)} aria-label={`${longDay(date)}. ${said.join(', ') || 'No calls'}`} className={`${style} cursor-pointer ${today ? '' : 'hover:bg-page'}`}>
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
      {tally.length > 0 && (
        <ul aria-label="What the marks mean" className="mt-2 grid auto-cols-fr grid-flow-col gap-1 border-t border-line pt-3 text-center">
          {tally.map((state) => {
            const latest = days.flatMap((day) => day.doses).findLast((dose) => dose.state === state && dose.call)?.call
            const count = (
              <>
                <span className="flex h-5 items-center gap-1.5 font-semibold tabular-nums">
                  <Bubble state={state} className="size-3.5" />
                  {COUNTED.includes(state) && <Count n={states.filter((other) => other === state).length} />}
                </span>
                <span className="text-[0.8125rem] leading-tight text-muted">{STATE_LABELS[state]}</span>
              </>
            )
            const look = 'flex min-w-0 flex-col items-center gap-0.5'
            return (
              <li key={state} className="flex min-w-0 justify-center">
                {latest ? (
                  <button type="button" onClick={() => onOpen(latest.id)} className={`${look} -my-1 cursor-pointer rounded-lg px-1 py-1 hover:bg-page`}>
                    {count}
                  </button>
                ) : (
                  <span className={look}>{count}</span>
                )}
              </li>
            )
          })}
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

/** A count that settles in afresh each time it changes. */
function Count({ n }: { n: number }) {
  return <span key={n} className="enter">{n}</span>
}
