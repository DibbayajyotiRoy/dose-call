import { AnimatePresence } from 'motion/react'
import { useState } from 'react'

import type { Setup, Stopped } from '../api'
import Banner from '../ui/Banner'
import { clock } from '../ui/format'
import Sheet from '../ui/Sheet'
import { useNow } from '../ui/useNow'
import CallNowCard from './CallNowCard'
import CallSheet from './CallSheet'
import DaySheet from './DaySheet'
import { devView } from './devView'
import Messages from './Messages'
import NoteBox from './NoteBox'
import Summary from './Summary'
import { useUrgent } from './useUrgent'
import { useWeek } from './useWeek'
import { dueAt, scheduleTimes } from './week'
import WeekStrip from './WeekStrip'

interface Props {
  setup: Setup
  crowded: boolean // someone else's urgent line takes room above
  phoneCalls: boolean | null // from /api/health; null until it has loaded
  justSetUp: boolean
  onEdit: () => void
  onStopped: (stopped: Stopped | null) => void
  messagesOpen: boolean // asked for from the menu
  onMessagesClose: () => void
}

type Open = { call: number; play?: boolean } | { day: Date } | 'messages' | null

const LINK = 'inline-flex min-h-11 cursor-pointer items-center font-semibold underline underline-offset-4 decoration-edge'

export default function Home({ setup, crowded, phoneCalls, justSetUp, onEdit, onStopped, messagesOpen, onMessagesClose }: Props) {
  const { calls, loaded, error, refresh } = useWeek()
  const [open, setOpen] = useState<Open>(null)
  const now = useNow(10_000)
  const devCall = devView === 'sheet' ? calls.find((call) => call.message) : undefined
  const openedCall = typeof open === 'object' && open && 'call' in open ? calls.find((call) => call.id === open.call) : devCall
  const urgent = useUrgent(calls, openedCall)
  // changes when a call finishes, not on every poll
  const finished = calls.filter((call) => call.status === 'done' || call.status === 'unanswered').map((call) => `${call.id}:${call.outcome}`).join()
  const name = setup.parent_name
  const messages = calls.filter((call) => call.message)
  const openCall = (id: number) => setOpen({ call: id })
  const close = () => {
    setOpen(null)
    onMessagesClose()
  }

  return (
    <main className="grid grid-cols-1 items-start gap-6 pt-2 max-md:[@media(max-height:760px)]:gap-3 md:grid-cols-2 md:grid-rows-[auto_1fr] md:gap-x-8 lg:grid-cols-3">
      <div className="min-w-0 space-y-2">
        <CallNowCard setup={setup} phoneCalls={phoneCalls} justSetUp={justSetUp} now={now} calls={calls} loaded={loaded} urgent={urgent} onCalled={refresh} onOpen={openCall} onHear={(id) => setOpen({ call: id, play: true })} onEdit={onEdit} onStopped={onStopped} />
        {error && <Banner>{error}</Banner>}
      </div>

      <section aria-labelledby="week-title" className="min-w-0 md:col-start-2 md:row-span-2 md:row-start-1">
        <h2 id="week-title" className="sr-only text-xl font-bold leading-tight lg:not-sr-only lg:mb-1">
          This week
        </h2>
        {loaded ? (
          <>
            <WeekStrip setup={setup} now={now} calls={calls} onDay={(day) => setOpen({ day })} />
            {/* an urgent call leaves no room, or attention, for the week's summary on a phone */}
            <div className={urgent || crowded ? 'max-md:hidden' : ''}>
              <Summary finished={finished} />
            </div>
          </>
        ) : (
          <p role="status" className="text-muted">
            {error ? 'The week could not be loaded. Trying again…' : 'Loading the week…'}
          </p>
        )}
      </section>

      <div className="min-w-0 md:col-start-1 md:row-start-2">
        <NoteBox name={name} finished={finished} />
      </div>

      <div className="hidden min-w-0 space-y-4 lg:col-start-3 lg:row-span-2 lg:row-start-1 lg:block">
        {/* on a wide screen there is room for these; on a phone they are in the menu */}
        <section aria-labelledby="messages-title">
          <div className="flex items-center justify-between gap-3">
            <h2 id="messages-title" className="text-xl font-bold leading-tight">
              What {name} said
            </h2>
            {messages.length > 3 && (
              <button type="button" onClick={() => setOpen('messages')} className={LINK}>
                All messages
              </button>
            )}
          </div>
          {loaded && <Messages calls={messages.slice(0, 3)} now={now} brief onOpen={openCall} />}
        </section>
        <section aria-labelledby="schedule-title">
          <h2 id="schedule-title" className="mb-1 text-xl font-bold leading-tight">
            Schedule
          </h2>
          <ul className="max-h-40 overflow-y-auto" tabIndex={0} aria-labelledby="schedule-title">
            {scheduleTimes(setup).map((time) => (
              <li key={time} className="flex gap-3 leading-snug">
                <span className="w-20 shrink-0 font-semibold tabular-nums">{clock(time)}</span>
                <span className="min-w-0 wrap-break-word first-letter:uppercase">{dueAt(setup, time)}</span>
              </li>
            ))}
          </ul>
        </section>
        <nav aria-label="More" className="flex flex-wrap gap-x-4 border-t border-line">
          <button type="button" onClick={onEdit} className={LINK}>
            Edit schedule
          </button>
          <a href="/connect" className={LINK}>
            Connect your AI agent
          </a>
        </nav>
      </div>

      <AnimatePresence>
        {openedCall ? (
          <CallSheet key="call" call={openedCall} calls={calls} name={name} play={typeof open === 'object' && open && 'call' in open ? open.play : false} onOpen={openCall} onClose={close} />
        ) : typeof open === 'object' && open && 'day' in open ? (
          <DaySheet key="day" setup={setup} calls={calls} now={now} date={open.day} onOpen={openCall} onClose={close} />
        ) : open === 'messages' || messagesOpen ? (
          <Sheet key="messages" title={`What ${name} said`} onClose={close}>
            <Messages calls={messages} now={now} onOpen={openCall} />
          </Sheet>
        ) : null}
      </AnimatePresence>
    </main>
  )
}
