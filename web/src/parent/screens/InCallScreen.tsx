import { Check, Ellipsis, LoaderCircle, Mic, MicOff, Phone, PhoneOutgoing, Volume2 } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'

import Avatar from '../components/Avatar'
import CallTimer from '../components/CallTimer'
import MicLevel from '../components/MicLevel'
import RoundButton from '../components/RoundButton'
import Subtitles from '../components/Subtitles'
import type { CallSession } from '../useCallSession'

function status({ state, muted, lines, labels }: CallSession) {
  if (state === 'speaking') return { Icon: Volume2, text: labels.speaking, tone: 'text-white' }
  if (state === 'listening') {
    return muted
      ? { Icon: MicOff, text: labels.muted, tone: 'text-amber-300' }
      : { Icon: Mic, text: labels.speakNow, tone: 'text-green-300' }
  }
  return lines.length
    ? { Icon: Ellipsis, text: labels.oneMoment, tone: 'text-white/80' }
    : { Icon: PhoneOutgoing, text: `${labels.connecting}…`, tone: 'text-white/80' }
}

/** The conversation: who is calling, what is happening, what was said, and the phone controls. */
export default function InCallScreen({ session }: { session: CallSession }) {
  const still = useReducedMotion()
  const { Icon, text, tone } = status(session)
  const listening = session.state === 'listening'
  const pulsing = !still && !listening
  const { labels } = session
  // Answered, nothing said yet: show at once that the tap worked.
  const connecting = session.state === 'thinking' && session.lines.length === 0

  return (
    <>
      <header className="flex w-full items-center gap-4 text-left">
        <Avatar className="size-16 [@media(max-height:700px)]:size-12" />
        <div>
          <h1 className="text-2xl font-semibold">Dose Call</h1>
          <CallTimer startedAt={session.startedAt} />
        </div>
      </header>

      <p role="status" className={`mt-5 flex items-center justify-center gap-3 text-3xl leading-snug font-semibold text-balance [@media(max-height:700px)]:mt-2 [@media(max-height:700px)]:text-2xl ${tone}`}>
        <motion.span
          key={session.state}
          aria-hidden
          animate={pulsing ? { opacity: [1, 0.35, 1] } : { opacity: 1 }}
          transition={{ duration: 1.2, repeat: pulsing ? Infinity : 0 }}
        >
          <Icon className="size-9" />
        </motion.span>
        {text}
      </p>

      {connecting ? (
        <div aria-hidden className="flex flex-1 items-center justify-center">
          <LoaderCircle className="size-28 animate-spin text-white" strokeWidth={1.5} />
        </div>
      ) : (
        <Subtitles lines={session.lines} labels={labels} />
      )}

      {/* Fixed height, so the controls never move under the parent's finger. */}
      <div className="flex h-36 w-full shrink-0 flex-col justify-end gap-3 [@media(max-height:700px)]:h-28 [@media(max-height:700px)]:gap-1">
        {listening && (
          <>
            <MicLevel level={session.level} />
            <motion.button
              type="button"
              onClick={session.doneSpeaking}
              whileTap={{ scale: 0.96 }}
              className="flex min-h-18 [@media(max-height:700px)]:min-h-12 w-full items-center justify-center gap-3 rounded-full bg-white px-6 py-2 text-xl leading-snug font-semibold text-balance text-call-bg"
            >
              <Check aria-hidden className="size-7 text-taken" strokeWidth={3} />
              {labels.done}
            </motion.button>
          </>
        )}
      </div>

      <div className="mt-6 flex w-full justify-center gap-14 [@media(max-height:700px)]:mt-3">
        <RoundButton
          icon={session.muted ? MicOff : Mic}
          label={labels.mute}
          tone={session.muted ? 'active' : 'plain'}
          pressed={session.muted}
          onPress={session.toggleMute}
        />
        <RoundButton icon={Phone} iconClass="rotate-[135deg] fill-current" label={labels.endCall} tone="end" onPress={session.hangUp} />
      </div>
    </>
  )
}
