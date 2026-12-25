import type { Call } from '../api'
import { callState } from '../ui/callState'
import OutcomeTag from '../ui/OutcomeTag'

export default function CallChip({ call, label, onOpen }: { call: Call; label: string; onOpen: (id: number) => void }) {
  return (
    <button
      type="button"
      onClick={() => onOpen(call.id)}
      className="flex min-h-12 w-full cursor-pointer items-center justify-between gap-2 rounded-2xl pl-4 pr-3 sm:rounded-full sm:pl-3.5 sm:pr-2 text-sm font-semibold tabular-nums ring-1 ring-inset ring-line transition-[background-color] hover:bg-canvas"
    >
      {label}
      <OutcomeTag state={callState(call)} />
    </button>
  )
}
