import type { Call } from '../api'
import Card from '../ui/Card'
import { clock, dateKey, dayName, daysAgo } from '../ui/format'
import CallbackNote from './CallbackNote'
import CallChip from './CallChip'
import PhoneCallTag from './PhoneCallTag'

const DAYS = 7

/** Seven days, today first; every call opens its details. */
export default function WeekView({ calls, now, onOpen }: { calls: Call[]; now: Date; onOpen: (id: number) => void }) {
  return (
    <section aria-labelledby="week-title">
      <h2 id="week-title" className="mb-3 text-lg font-bold">
        This week
      </h2>
      <Card className="divide-y divide-line py-1">
        {Array.from({ length: DAYS }, (_, offset) => {
          const date = daysAgo(offset)
          const key = dateKey(date)
          const dayCalls = calls.filter((call) => call.date === key).sort((a, b) => a.dose_time.localeCompare(b.dose_time) || a.id - b.id)
          return (
            <div key={key} className="py-3 sm:flex sm:items-start sm:gap-4">
              <h3 className="mb-2 flex items-baseline gap-2 sm:mb-0 sm:w-36 sm:shrink-0 sm:flex-col sm:gap-0 sm:pt-1.5">
                <span className="font-semibold">{dayName(key)}</span>
                <span className="text-sm text-muted">{date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}</span>
              </h3>
              {dayCalls.length === 0 ? (
                <p className="text-sm text-muted sm:pt-3">No calls</p>
              ) : (
                <ul className="grid gap-2 sm:flex sm:flex-1 sm:flex-wrap">
                  {dayCalls.map((call) => (
                    <li key={call.id} className="flex flex-col gap-1">
                      <CallChip call={call} label={clock(call.dose_time)} onOpen={onOpen} />
                      <CallbackNote call={call} now={now} />
                      <PhoneCallTag channel={call.channel} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )
        })}
      </Card>
    </section>
  )
}
