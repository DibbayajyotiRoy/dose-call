import type { Call, Outcome } from '../api'

export type TagState = Outcome | 'ended_early' | 'calling' | 'upcoming' | 'starts_tomorrow' | 'none'

/** The tag state of a call: its outcome, or "calling" while it is still going on. */
export function callState(call: Call): TagState {
  if (call.status === 'ringing' || call.status === 'active') return 'calling'
  // "done" means the parent picked up, so an unanswered outcome is a call they cut short
  if (call.status === 'done' && call.outcome === 'unanswered') return 'ended_early'
  return call.outcome ?? 'unanswered'
}
