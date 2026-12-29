import type { Call, Setup } from '../api'
import { callState, type TagState } from '../ui/callState'
import { dateKey } from '../ui/format'

export interface Dose {
  key: string
  time: string
  what: string // what the family calls the medicines due then
  call?: Call // the latest try
  state: TagState | null // null: a past day with no call
  other: boolean // not at a scheduled time
}

export const scheduleTimes = (setup: Setup) => [...new Set(setup.medicines.flatMap((medicine) => medicine.times))].sort()

/** The next scheduled call after `now`: today's, or else tomorrow's first. None with no daily times. `times` are sorted. */
export function nextTime(times: string[], now: Date) {
  const later = times.find((time) => time > now.toTimeString().slice(0, 5))
  const time = later ?? times[0]
  return time ? { time, today: Boolean(later) } : undefined
}

export const dueAt = (setup: Setup, time: string) => setup.medicines.filter((m) => m.times.includes(time)).map((m) => m.purpose || m.name).join(', ')

export const longDay = (date: Date) => date.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

/** One day of the strip: its scheduled doses in order, then any other calls. `calls` are newest first. */
export function dayDoses(setup: Setup, calls: Call[], now: Date, date: Date): Dose[] {
  const day = dateKey(date)
  const isToday = day === dateKey(now)
  const time24 = now.toTimeString().slice(0, 5)
  const [savedDay = '', savedTime = ''] = setup.setup_saved_at?.split(' ') ?? []
  const times = scheduleTimes(setup)
  const onDay = calls.filter((call) => call.date === day)

  const scheduled = times.map((time) => {
    // newest first, so this is the latest try (a call-back wins over the first call)
    const call = onDay.find((c) => c.dose_time === time)
    const state: TagState | null = call
      ? callState(call)
      : !isToday
        ? null
        : time > time24
          ? 'upcoming'
          : savedDay === day && time < savedTime.slice(0, 5)
            ? 'starts_tomorrow'
            : 'none'
    return { key: time, time, what: dueAt(setup, time), call, state, other: false }
  })
  // ponytail: a call at an unscheduled time counts as "other"; so does one at a time since removed from the schedule
  const others = onDay
    .filter((call) => !times.includes(call.dose_time))
    .reverse()
    .map((call) => ({ key: `call-${call.id}`, time: call.dose_time, what: call.medicines, call, state: callState(call), other: true }))
  return [...scheduled, ...others]
}

