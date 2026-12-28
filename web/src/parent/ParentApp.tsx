import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useEffect } from 'react'

import { isGuest } from '../api'

import EndedScreen from './screens/EndedScreen'
import InCallScreen from './screens/InCallScreen'
import IncomingScreen from './screens/IncomingScreen'
import SetupScreen from './screens/SetupScreen'
import WaitingScreen from './screens/WaitingScreen'
import { useCallSession, type CallSession } from './useCallSession'

/** Which screen a state shows; speaking, listening and thinking share the in-call screen. */
function screenFor(session: CallSession) {
  switch (session.state) {
    case 'setup':
      return { key: 'setup', element: <SetupScreen session={session} /> }
    case 'waiting':
      return { key: 'waiting', element: <WaitingScreen session={session} /> }
    case 'ringing':
      return { key: 'ringing', element: <IncomingScreen session={session} /> }
    case 'ended':
      return { key: 'ended', element: <EndedScreen session={session} /> }
    default:
      return { key: 'call', element: <InCallScreen session={session} /> }
  }
}

/** The parent's phone: looks and behaves like the phone's own call app. */
export default function ParentApp() {
  const session = useCallSession()
  const still = useReducedMotion()
  const { key, element } = screenFor(session)

  // Dark status bar to match the call screen.
  useEffect(() => {
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', '#131313')
  }, [])

  return (
    <div className="on-dark fixed inset-0 flex justify-center overflow-hidden bg-call-bg text-white select-none">
      <AnimatePresence mode="wait" initial={false}>
        <motion.main
          key={key}
          lang={session.labels.lang}
          className="flex h-full w-full max-w-[480px] flex-col items-center px-6 pt-[max(2rem,env(safe-area-inset-top))] pb-[max(2rem,env(safe-area-inset-bottom))] text-center"
          initial={{ opacity: 0, scale: still ? 1 : 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
        >
          {isGuest && (
            // the sample's visitor is playing the parent, and may not read their language
            <p lang="en" role="status" className="mb-3 w-full rounded-[10px] bg-white/10 px-4 py-2 text-lg leading-snug text-balance">
              {session.state === 'ended' ? 'Now go back to the first tab to see the answer.' : `You are ${session.name || 'the parent'}. Say: yes, I took it.`}
            </p>
          )}
          {element}
        </motion.main>
      </AnimatePresence>
    </div>
  )
}
