import type { Call, Setup } from '../api'
import Card from '../ui/Card'
import { clock, dateKey, daysAgo } from '../ui/format'
import { callState, type TagState } from '../ui/callState'
import OutcomeTag from '../ui/OutcomeTag'
import CallbackNote from './CallbackNote'
import PhoneCallTag from './PhoneCallTag'

interface Props {
  setup: Setup
  now: Date
  calls: Call[]
  onOpen: (id: number) => void
}

/** Today's dose times and extra calls in order, each with what happened. */
export default function TodayTimeline({ setup, now, calls, onOpen }: Props) {
  const today = dateKey(daysAgo(0))
  const time24 = now.toTimeString().slice(0, 5)
  const [savedDay, savedTime = ''] = setup.setup_saved_at?.split(' ') ?? []
  const scheduled = new Set(setup.medicines.flatMap((medicine) => medicine.times))
  // ponytail: a call at an unscheduled time is taken to be "Call now"; a time removed from the schedule today reads the same
  const times = [...new Set([...scheduled, ...calls.filter((c) => c.date === today).map((c) => c.dose_time)])].sort()

  const stateOf = (time: string): TagState => {
    if (time > time24) return 'upcoming'
    return savedDay === today && time < savedTime.slice(0, 5) ? 'starts_tomorrow' : 'none'
  }

  return (
    <section aria-labelledby="today-title">
      <h2 id="today-title" className="mb-3 text-lg font-bold">
        Today
      </h2>
      <Card className="py-2">
        {times.length === 0 ? (
          <p className="py-3 text-muted">No daily dose times yet. Add some with "Edit schedule".</p>
        ) : (
          <ol>
            {times.map((time, index) => {
              // calls are newest first, so this is the latest try (a call-back wins over the first call)
              const call = calls.find((c) => c.date === today && c.dose_time === time)
              const byHand = !scheduled.has(time)
              const what = byHand ? call?.medicines : setup.medicines.filter((m) => m.times.includes(time)).map((m) => m.purpose || m.name).join(', ')
              const row = (
                <>
                  <span aria-hidden className="relative flex w-3 shrink-0 justify-center self-stretch">
                    <span className={`absolute w-0.5 bg-line ${index === 0 ? 'top-1/2' : 'top-0'} ${index === times.length - 1 ? 'bottom-1/2' : 'bottom-0'}`} />
                    <span className={`relative self-center size-3 rounded-full ring-4 ring-surface ${call ? 'bg-brand' : 'bg-line'}`} />
                  </span>
                  <span className="min-w-0 flex-1 py-3 text-left">
                    <span className="block font-semibold tabular-nums">{clock(time)}</span>
                    {byHand && <span className="block text-sm font-semibold text-brand-strong">Called by you</span>}
                    <span className="block truncate text-sm text-muted first-letter:uppercase">{what}</span>
                    {call && <CallbackNote call={call} now={now} />}
                    {call && <PhoneCallTag channel={call.channel} />}
                  </span>
                  <OutcomeTag state={call ? callState(call) : stateOf(time)} />
                </>
              )
              return (
                <li key={time}>
                  {call ? (
                    <button type="button" onClick={() => onOpen(call.id)} className="flex w-full cursor-pointer items-center gap-3 rounded-xl hover:bg-canvas/60">
                      {row}
                    </button>
                  ) : (
                    <div className="flex items-center gap-3">{row}</div>
                  )}
                </li>
              )
            })}
          </ol>
        )}
      </Card>
    </section>
  )
}
