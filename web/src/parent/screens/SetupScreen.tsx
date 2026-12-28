import { Mic, Phone, Volume2 } from 'lucide-react'
import { motion } from 'motion/react'

import Avatar from '../components/Avatar'
import ErrorLine from '../components/ErrorLine'
import type { CallSession } from '../useCallSession'

/** First open: one button that unlocks sound and asks for the microphone. */
export default function SetupScreen({ session }: { session: CallSession }) {
  return (
    <>
      <div className="flex flex-1 flex-col items-center justify-center gap-6">
        <Avatar className="size-36" />
        <h1 className="text-4xl font-semibold">Dose Call</h1>
        <p className="flex items-center gap-5 text-lg text-white/75">
          <span className="flex items-center gap-2">
            <Volume2 aria-hidden className="size-6" /> {session.labels.ring}
          </span>
          <span className="flex items-center gap-2">
            <Mic aria-hidden className="size-6" /> {session.labels.talk}
          </span>
        </p>
      </div>
      <div className="flex w-full flex-col gap-4">
        <ErrorLine error={session.error} />
        <motion.button
          type="button"
          onClick={session.turnOn}
          whileTap={{ scale: 0.96 }}
          className="flex min-h-24 w-full items-center justify-center gap-4 rounded-full px-6 py-3 leading-snug text-balance bg-call-answer text-2xl font-semibold text-call-bg"
        >
          <Phone aria-hidden className="size-9 shrink-0 fill-current" />
          {session.labels.turnOn}
        </motion.button>
      </div>
    </>
  )
}
