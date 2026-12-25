import { AlertTriangle, CalendarClock, Check, Clock, Minus, PhoneCall, PhoneMissed, PhoneOff } from 'lucide-react'

import type { TagState } from './callState'

const TAGS = {
  taken: { label: 'Taken', icon: Check, style: 'bg-taken-soft text-taken' },
  not_yet: { label: 'Not yet', icon: Clock, style: 'bg-notyet-soft text-notyet' },
  problem: { label: 'Problem', icon: AlertTriangle, style: 'bg-problem-soft text-problem' },
  unanswered: { label: 'No answer', icon: PhoneMissed, style: 'bg-unanswered-soft text-unanswered' },
  ended_early: { label: 'Ended early', icon: PhoneOff, style: 'bg-unanswered-soft text-unanswered' },
  calling: { label: 'Calling', icon: PhoneCall, style: 'bg-brand-soft text-brand-strong' },
  upcoming: { label: 'Coming up', icon: Clock, style: 'bg-canvas text-muted ring-1 ring-inset ring-line' },
  starts_tomorrow: { label: 'Starts tomorrow', icon: CalendarClock, style: 'bg-canvas text-muted ring-1 ring-inset ring-line' },
  none: { label: 'Not called', icon: Minus, style: 'bg-canvas text-muted ring-1 ring-inset ring-line' },
}

/** A coloured chip with an icon and words, so the state never rests on colour alone. */
export default function OutcomeTag({ state }: { state: TagState }) {
  const { label, icon: Icon, style } = TAGS[state]
  return (
    <span className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-sm font-semibold ${style}`}>
      <Icon size={14} strokeWidth={2.5} aria-hidden />
      {label}
    </span>
  )
}
