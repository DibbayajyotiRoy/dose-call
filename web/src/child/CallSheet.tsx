import type { Call } from '../api'
import Banner from '../ui/Banner'
import { clock, dayName } from '../ui/format'
import { callState } from '../ui/callState'
import OutcomeTag from '../ui/OutcomeTag'
import Sheet from '../ui/Sheet'
import { useTrace } from '../ui/useTrace'
import PhoneCallTag from './PhoneCallTag'
import Recording from './Recording'
import Transcript from './Transcript'
import TurnSpeeds from './TurnSpeeds'

interface Props {
  call: Call
  name: string
  onClose: () => void
}

export default function CallSheet({ call, name, onClose }: Props) {
  const { trace, error } = useTrace(call.id, call.status)

  return (
    <Sheet title={`${dayName(call.date)}, ${clock(call.dose_time)}`} onClose={onClose}>
      <div className="space-y-3 rounded-2xl bg-surface p-4 ring-1 ring-line">
        <OutcomeTag state={callState(call)} />
        <PhoneCallTag channel={call.channel} />
        <p className="text-lg font-semibold leading-snug text-pretty">{call.message ?? 'The call is still going on.'}</p>
        <p className="text-sm text-muted">{call.medicines}</p>
      </div>
      {call.has_recording && <Recording key={call.id} id={call.id} />}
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
    </Sheet>
  )
}
