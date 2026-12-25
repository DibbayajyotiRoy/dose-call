import { ChevronRight, MessageCircle } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import type { Call } from '../api'
import Button from '../ui/Button'
import Card from '../ui/Card'
import { clock, dayName } from '../ui/format'
import { callState } from '../ui/callState'
import OutcomeTag from '../ui/OutcomeTag'
import CallbackNote from './CallbackNote'
import PhoneCallTag from './PhoneCallTag'

const SHOWN = 3

export default function Messages({ calls, now, onOpen }: { calls: Call[]; now: Date; onOpen: (id: number) => void }) {
  const [all, setAll] = useState(false)
  const reduced = useReducedMotion()
  const messages = calls.filter((call) => call.message)

  return (
    <section aria-labelledby="messages-title">
      <h2 id="messages-title" className="mb-3 text-lg font-bold">
        Latest messages
      </h2>
      {messages.length === 0 ? (
        <Card className="flex items-center gap-3 text-muted">
          <MessageCircle size={22} className="shrink-0" aria-hidden />
          <p>No messages yet. After a call, you'll read here what was said.</p>
        </Card>
      ) : (
        <ul className="space-y-3" aria-live="polite">
          <AnimatePresence initial={false}>
            {(all ? messages : messages.slice(0, SHOWN)).map((call) => (
              <motion.li
                key={call.id}
                layout={!reduced}
                initial={{ opacity: 0, y: reduced ? 0 : -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
              >
                <button type="button" onClick={() => onOpen(call.id)} className="block w-full cursor-pointer rounded-3xl text-left">
                  <Card className="hover:ring-brand/40">
                    <p className="font-medium leading-snug text-pretty">{call.message}</p>
                    <CallbackNote call={call} now={now} />
                    <div className="mt-3 flex items-center gap-2 text-sm text-muted">
                      <OutcomeTag state={callState(call)} />
                      <PhoneCallTag channel={call.channel} />
                      <span className="flex-1 tabular-nums">
                        {dayName(call.date)}, {clock(call.dose_time)}
                      </span>
                      <ChevronRight size={18} aria-hidden />
                    </div>
                  </Card>
                </button>
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}
      {messages.length > SHOWN && (
        <Button variant="quiet" className="mt-2 w-full" onClick={() => setAll(!all)}>
          {all ? 'Show fewer' : `Show all ${messages.length}`}
        </Button>
      )}
    </section>
  )
}
