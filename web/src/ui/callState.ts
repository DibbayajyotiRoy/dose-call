import type { Call, Outcome } from '../api'

export type TagState = Outcome | 'ended_early' | 'calling' | 'upcoming' | 'starts_tomorrow' | 'none'

export const STATE_LABELS: Record<TagState, string> = {
  taken: 'Taken',
  not_yet: 'Not yet',
  problem: 'Problem',
  unanswered: 'No answer',
  ended_early: 'Ended early',
  calling: 'On now',
  upcoming: 'Coming up',
  starts_tomorrow: 'Starts tomorrow',
  none: 'Not called',
}

export const isLive = (call: Call) => call.status === 'ringing' || call.status === 'active'

/** The tag state of a call: its outcome, or "calling" while it is still going on. */
export function callState(call: Call): TagState {
  if (isLive(call)) return 'calling'
  if (call.urgent) return 'problem'
  // "done" means the parent picked up, so an unanswered outcome is a call they cut short
  if (call.status === 'done' && call.outcome === 'unanswered') return 'ended_early'
  return call.outcome ?? 'unanswered'
}

/** How they sounded, when it is worth saying. */
export const moodLine = (call: Call) => (call.mood && call.mood !== 'calm' ? `Sounded ${call.mood}` : '')
