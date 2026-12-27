import Bubble from './Bubble'
import { STATE_LABELS, type TagState } from './callState'

/** The call's bubble and what it means in words. */
export default function OutcomeTag({ state }: { state: TagState }) {
  return (
    <span className="inline-flex shrink-0 items-center gap-1.5 font-semibold">
      <Bubble state={state} className="size-5" />
      {STATE_LABELS[state]}
    </span>
  )
}
