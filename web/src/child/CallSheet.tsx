import type { Call } from '../api'
import Banner from '../ui/Banner'
import Bubble from '../ui/Bubble'
import Button from '../ui/Button'
import { callState, moodLine, STATE_LABELS } from '../ui/callState'
import { clock, dayName, parseStamp } from '../ui/format'
import Sheet from '../ui/Sheet'
import { useTrace } from '../ui/useTrace'
import PhoneCallTag from './PhoneCallTag'
import Recording from './Recording'
import Transcript from './Transcript'
import TurnSpeeds from './TurnSpeeds'

interface Props {
  call: Call
  calls: Call[]
  name: string
  play?: boolean // opened with "Hear the call"
  onOpen: (id: number) => void
  onClose: () => void
}

export default function CallSheet({ call, calls, name, play, onOpen, onClose }: Props) {
  // call-backs share a dose time; the strip shows the latest, the others are reached from here
  const tries = calls.filter((other) => other.date === call.date && other.dose_time === call.dose_time)

  return (
    <Sheet title={`${dayName(call.date)}, ${clock(call.dose_time)}`} onClose={onClose}>
      <Details key={call.id} call={call} name={name} play={play} />
      {tries.length > 1 && (
        <section aria-label="Every try" className="border-t border-line pt-4">
          <h3 className="mb-2 text-[0.9375rem] font-medium">Every try at this time</h3>
          <div className="flex flex-wrap gap-2">
            {tries.toReversed().map((other) => (
              <Button key={other.id} variant="quiet" className={`min-h-11 px-3! text-[0.875rem] tabular-nums ring-1 ring-inset ring-line ${other.id === call.id ? 'bg-foil text-ink!' : ''}`} aria-pressed={other.id === call.id} onClick={() => onOpen(other.id)}>
                {clock(parseStamp(other.created_at).toTimeString().slice(0, 5))} · {STATE_LABELS[callState(other)]}
              </Button>
            ))}
          </div>
        </section>
      )}
    </Sheet>
  )
}

function Details({ call, name, play }: { call: Call; name: string; play?: boolean }) {
  const { trace, error } = useTrace(call.id, call.status)

  return (
    <>
      {/* what happened first; the recording, words and timings after */}
      <div className="space-y-1.5">
        {/* the mark says how it went; the sentence says the rest */}
        <p className="flex gap-2.5 text-xl font-semibold leading-snug wrap-break-word">
          <Bubble state={callState(call)} className="mt-0.5 size-6" />
          <span className="sr-only">{STATE_LABELS[callState(call)]}. </span>
          <span className="min-w-0">{call.message ?? 'The call is still going on.'}</span>
        </p>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 pl-8.5 text-[0.875rem] text-muted">
          <span className="min-w-0 wrap-break-word">{call.medicines}</span>
          {moodLine(call) && <span>{moodLine(call)}</span>}
          <PhoneCallTag channel={call.channel} />
        </p>
      </div>
      {call.has_recording && <Recording id={call.id} start={play} />}
      {error && <Banner>{error}</Banner>}
      {!trace && !error && (
        <p role="status" className="text-muted">
          Loading the conversation…
        </p>
      )}
      {trace && (
        <>
          <Transcript lines={trace.call.transcript} name={name} />
          <TurnSpeeds events={trace.events} />
        </>
      )}
    </>
  )
}
