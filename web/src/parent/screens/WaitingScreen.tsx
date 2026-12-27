import { PhoneIncoming } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'

import { isGuest } from '../../api'
import { useNow } from '../../ui/useNow'
import ErrorLine from '../components/ErrorLine'
import type { CallSession } from '../useCallSession'

/** Standby: a clock, like a resting phone. */
export default function WaitingScreen({ session }: { session: CallSession }) {
  const now = useNow(1000)
  const still = useReducedMotion()
  const { lang, calendar } = session.labels
  const date = calendar
    ? `${calendar.days[now.getDay()]}, ${now.getDate()} ${calendar.months[now.getMonth()]}`
    : now.toLocaleDateString(`${lang}-IN-u-nu-latn`, { weekday: 'long', day: 'numeric', month: 'long' })

  return (
    <>
      <div className="mt-[10vh] flex flex-col gap-2">
        <p className="text-8xl font-light tracking-tight tabular-nums">
          {now.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }).replace(/\s?[ap]m$/i, '')}
        </p>
        <p className="text-xl text-white/75">
          {date}
        </p>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center gap-5">
        <motion.div
          aria-hidden
          className="grid size-28 place-items-center rounded-full bg-white/8 text-call-answer"
          animate={still ? undefined : { scale: [1, 1.06, 1] }}
          transition={{ duration: 3.5, repeat: Infinity, ease: 'easeInOut' }}
        >
          <PhoneIncoming className="size-12" />
        </motion.div>
        <p role="status" lang={isGuest ? 'en' : undefined} className="text-xl leading-normal text-balance text-white/85">
          {isGuest ? 'Waiting for the call…' : session.labels.waiting}
        </p>
      </div>
      <ErrorLine error={session.error} />
    </>
  )
}
