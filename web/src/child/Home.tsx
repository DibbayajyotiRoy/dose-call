import { Pencil } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useState } from 'react'

import type { Setup, Stopped } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Panel from '../ui/Panel'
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
import { scheduleTimes } from './week'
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

// below lg each part of the left column is its own panel; from lg they share one
const PHONE_PANEL = 'max-lg:rounded-2xl max-lg:bg-white max-lg:shadow-panel'
const TITLE = 'text-[0.9375rem] font-medium'
const TOOL = 'min-h-11 px-3! text-[0.875rem]'

export default function Home({ setup, crowded, phoneCalls, justSetUp, onEdit, onStopped, messagesOpen, onMessagesClose }: Props) {
  const { calls, loaded, error, refresh } = useWeek(setup.person ?? '1')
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
    <main className="flex flex-col gap-3 lg:min-h-0 lg:flex-1 lg:gap-4">
      <div className="contents lg:flex lg:shrink-0 lg:gap-4">
        <div className="contents lg:flex lg:w-[22.5rem] lg:shrink-0 lg:flex-col lg:rounded-2xl lg:bg-white lg:shadow-panel lg:[view-transition-name:main-panel]">
          <div className={`order-1 space-y-2 p-4 lg:flex-1 lg:p-6 max-lg:[view-transition-name:main-panel] ${PHONE_PANEL}`}>
            <CallNowCard setup={setup} phoneCalls={phoneCalls} justSetUp={justSetUp} now={now} calls={calls} loaded={loaded} urgent={urgent} onCalled={refresh} onOpen={openCall} onHear={(id) => setOpen({ call: id, play: true })} onEdit={onEdit} onStopped={onStopped} />
            {error && <Banner>{error}</Banner>}
          </div>
          <div className={`order-3 p-1 lg:border-t lg:border-line lg:p-3 ${PHONE_PANEL}`}>
            <NoteBox name={name} finished={finished} />
          </div>
        </div>

        <Panel aria-labelledby="week-title" className="order-2 p-2 lg:flex-1 lg:px-5 lg:pt-3 lg:pb-4">
          {/* on a phone the grid needs no heading, and editing is in the menu */}
          <div className="sr-only lg:not-sr-only lg:mb-1 lg:flex lg:items-center lg:justify-between lg:gap-3">
            <h2 id="week-title" className={TITLE}>
              This week
            </h2>
            <Button variant="quiet" className={`${TOOL} -mr-3 max-lg:hidden`} onClick={onEdit}>
              <Pencil size={16} aria-hidden />
              Edit schedule
            </Button>
          </div>
          {loaded ? (
            <div className="enter">
              <WeekStrip setup={setup} now={now} calls={calls} onDay={(day) => setOpen({ day })} />
              {/* an urgent call leaves no room, or attention, for the week's summary on a phone */}
              <div className={urgent || crowded ? 'max-lg:hidden' : scheduleTimes(setup).length > 4 ? 'max-lg:[@media(max-height:760px)]:hidden' : ''}>
                <Summary finished={finished} />
              </div>
            </div>
          ) : (
            <p role="status" className="min-h-60 p-2 text-muted">
              <span className="late block">{error ? 'The week could not be loaded. Trying again…' : 'Loading the week…'}</span>
            </p>
          )}
        </Panel>
      </div>

      {/* on a wide screen there is room for these; on a phone they are in the menu */}
      <Panel aria-labelledby="messages-title" className={`order-4 hidden flex-col px-5 py-3 lg:flex ${loaded ? 'min-h-0' : 'min-h-64'}`}>
        <div className="flex min-h-11 items-center justify-between gap-3">
          <h2 id="messages-title" className={TITLE}>
            What {name} said
          </h2>
          {messages.length > 3 && (
            <Button variant="quiet" className={`${TOOL} -mr-3`} onClick={() => setOpen('messages')}>
              All messages
            </Button>
          )}
        </div>
        <div className={`min-h-0 overflow-y-auto ${loaded ? 'enter' : ''}`}>{loaded && <Messages calls={messages.slice(0, 3)} now={now} brief onOpen={openCall} />}</div>
      </Panel>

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
