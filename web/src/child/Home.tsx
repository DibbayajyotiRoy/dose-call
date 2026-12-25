import { Pencil } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useState } from 'react'

import type { Setup } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { useNow } from '../ui/useNow'
import CallNowCard from './CallNowCard'
import CallSheet from './CallSheet'
import { devView } from './devView'
import Messages from './Messages'
import TodayTimeline from './TodayTimeline'
import { useWeek } from './useWeek'
import WeekView from './WeekView'

export default function Home({ setup, onEdit }: { setup: Setup; onEdit: () => void }) {
  const { calls, error, refresh } = useWeek()
  const [openId, setOpenId] = useState<number | null>(null)
  const now = useNow(10_000)
  const devCall = devView === 'sheet' ? calls.find((call) => call.message) : undefined
  const open = calls.find((call) => call.id === openId) ?? devCall

  return (
    <main className="space-y-7">
      <CallNowCard name={setup.parent_name} calls={calls} onCalled={refresh} />
      {error && <Banner>{error}</Banner>}
      <TodayTimeline setup={setup} now={now} calls={calls} onOpen={setOpenId} />
      <Messages calls={calls} now={now} onOpen={setOpenId} />
      <WeekView calls={calls} now={now} onOpen={setOpenId} />
      <Button variant="secondary" className="w-full" onClick={onEdit}>
        <Pencil size={18} aria-hidden />
        Edit schedule
      </Button>
      <AnimatePresence>{open && <CallSheet call={open} name={setup.parent_name} onClose={() => setOpenId(null)} />}</AnimatePresence>
    </main>
  )
}
