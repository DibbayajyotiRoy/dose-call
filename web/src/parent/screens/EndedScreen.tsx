import { PhoneOff } from 'lucide-react'

import Avatar from '../components/Avatar'
import ErrorLine from '../components/ErrorLine'
import { formatDuration } from '../components/formatDuration'
import type { CallSession } from '../useCallSession'

/** Shown for a few seconds after a call. */
export default function EndedScreen({ session }: { session: CallSession }) {
  return (
    <>
      <div className="flex flex-1 flex-col items-center justify-center gap-4">
        <Avatar className="mb-4 size-32" />
        <h1 className="text-3xl font-semibold leading-tight">Dose Call</h1>
        <p role="status" className="flex items-center gap-3 text-2xl text-white/80">
          <PhoneOff aria-hidden className="size-7 text-red-300" /> {session.labels.callEnded}
        </p>
        <p className="text-xl text-white/70 tabular-nums">{formatDuration(session.durationMs)}</p>
      </div>
      <ErrorLine error={session.error} />
    </>
  )
}
