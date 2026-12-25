import { Phone, PhoneCall, Pill } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'

import Avatar from '../components/Avatar'
import ErrorLine from '../components/ErrorLine'
import RoundButton from '../components/RoundButton'
import type { CallSession } from '../useCallSession'

const RING_S = 2.4

/** The phone is ringing: Decline on the left, Answer on the right. */
export default function IncomingScreen({ session }: { session: CallSession }) {
  const still = useReducedMotion()
  const { labels } = session
  return (
    <>
      <p role="status" className="mt-4 flex items-center gap-2 text-lg text-white/75">
        <PhoneCall aria-hidden className="size-5" /> {labels.incoming}
      </p>
      <h1 className="mt-3 text-5xl font-semibold">Dose Call</h1>
      <p className="mt-3 flex items-center gap-2 text-2xl leading-normal text-balance text-white/85">
        <Pill aria-hidden className="size-6 shrink-0" /> {labels.reminder}
      </p>

      <div className="flex w-full flex-1 items-center justify-center">
        <div className="relative size-44">
          {[0, 1, 2].map((ring) => (
            <motion.span
              key={ring}
              aria-hidden
              className="absolute inset-0 rounded-full border-2 border-teal-300"
              initial={{ scale: still ? 1 + (ring + 1) * 0.14 : 1, opacity: still ? 0.3 : 0 }}
              animate={still ? undefined : { scale: [1, 1.8], opacity: [0.7, 0] }}
              transition={{ duration: RING_S, delay: (ring * RING_S) / 3, repeat: Infinity, ease: 'easeOut' }}
            />
          ))}
          <Avatar className="size-44" />
        </div>
      </div>

      <div className="mb-6">
        <ErrorLine error={session.error} />
      </div>
      <div className="flex w-full justify-between px-4">
        <RoundButton icon={Phone} iconClass="rotate-[135deg] fill-current" label={labels.decline} tone="end" onPress={session.decline} />
        <motion.div
          animate={still ? undefined : { y: [0, -10, 0] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: 'easeInOut' }}
        >
          <RoundButton icon={Phone} iconClass="fill-current" label={labels.answer} tone="answer" onPress={session.answer} />
        </motion.div>
      </div>
    </>
  )
}
