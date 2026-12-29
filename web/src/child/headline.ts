import type { Call, Stopped } from '../api'
import { callState } from '../ui/callState'
import { parseStamp, shortClock } from '../ui/format'

const RINGS_FOR_S = 50 // a pick-up is reported within seconds, so by now nobody has
const RESULT_LATE_S = 180

/** A call in progress, in a sentence. */
export function liveLine(name: string, call: Call | undefined, answered: boolean, seconds: number) {
  if (answered) return seconds < RESULT_LATE_S ? `Talking to ${name}` : 'Waiting for the result…'
  return ranOut(call, answered, seconds) ? `No answer from ${name} yet.` : `Ringing ${name}…`
}

/** A phone nobody picked up. Sarvam reports a missed or declined call only about two minutes after dialling. */
export function ranOut(call: Call | undefined, answered: boolean, seconds: number) {
  return call?.channel === 'phone' && !answered && seconds >= RINGS_FOR_S
}

/** Today as one sentence, from the latest finished call. `times` are the scheduled "HH:MM", sorted. */
export function headline(name: string, calls: Call[], times: string[], now: Date, today: string) {
  const call = calls.find((c) => c.date === today) // newest first
  if (!call) {
    if (times.length === 0) return { title: 'No daily call times yet.', again: '' }
    const later = times.find((time) => time > now.toTimeString().slice(0, 5))
    return { title: later ? `First call at ${shortClock(later)}.` : 'No calls today.', again: '' }
  }
  const medicine = times.includes(call.dose_time) ? `the ${shortClock(call.dose_time)} medicine` : 'the medicine'
  const callback = call.callback_at ? parseStamp(call.callback_at) : null
  const again = callback && callback > now ? `We'll call again at ${shortClock(callback.toTimeString().slice(0, 5))}.` : ''
  // a call with no answer may have its own reason: not placed, no result, cut off
  const reason = call.message && (call.status === 'unanswered' || !call.outcome) && !/didn't (answer|finish)/.test(call.message)
  const said: Record<string, string> = {
    taken: `${name} took ${medicine}.`,
    not_yet: `${name} hasn't taken it yet.`,
    problem: `${name} has a problem.`,
    ended_early: `The ${shortClock(call.dose_time)} call ended early.`,
  }
  return { title: reason ? call.message! : (said[callState(call)] ?? `${name} didn't answer at ${shortClock(call.dose_time)}.`), again }
}

/** When stopped calls come back, in a sentence. */
export function untilWhen({ until }: Stopped) {
  if (!until) return 'Until you start them again.'
  const day = new Date(`${until}T00:00`)
  return `They start again on ${day.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}.`
}
