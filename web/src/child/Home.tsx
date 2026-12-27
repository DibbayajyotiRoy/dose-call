import { Bot, Pencil, Smartphone } from 'lucide-react'
import { AnimatePresence } from 'motion/react'
import { useState } from 'react'

import type { Setup } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Card from '../ui/Card'
import { useNow } from '../ui/useNow'
import CallNowCard from './CallNowCard'
import CallSheet from './CallSheet'
import { devView } from './devView'
import Messages from './Messages'
import TodayTimeline from './TodayTimeline'
import { useWeek } from './useWeek'
import WeekView from './WeekView'

interface Props {
  setup: Setup
  phoneCalls: boolean | null // from /api/health; null until it has loaded
  justSetUp: boolean
  onEdit: () => void
}

const PARENT_LINK = { href: '/parent', target: '_blank', rel: 'noopener' }

export default function Home({ setup, phoneCalls, justSetUp, onEdit }: Props) {
  const { calls, error, refresh } = useWeek()
  const [openId, setOpenId] = useState<number | null>(null)
  const now = useNow(10_000)
  const devCall = devView === 'sheet' ? calls.find((call) => call.message) : undefined
  const open = calls.find((call) => call.id === openId) ?? devCall
  const ringsInBrowser = setup.phone === '' || phoneCalls === false

  return (
    <main className="space-y-7">
      <CallNowCard setup={setup} phoneCalls={phoneCalls} justSetUp={justSetUp} now={now} calls={calls} onCalled={refresh} />
      {ringsInBrowser && (
        <Card className="space-y-3">
          <p className="text-pretty">Calls ring on a web page. Open it on {setup.parent_name}'s phone and sign in, so they can answer.</p>
          <a {...PARENT_LINK} className="flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-brand-soft px-5 py-3 font-semibold text-brand-strong">
            <Smartphone size={20} aria-hidden />
            Open the parent's phone
          </a>
        </Card>
      )}
      {error && <Banner>{error}</Banner>}
      <TodayTimeline setup={setup} now={now} calls={calls} onOpen={setOpenId} />
      <Messages calls={calls} now={now} onOpen={setOpenId} />
      <a href="/connect" className="flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-brand-soft px-5 py-3 text-center font-semibold text-brand-strong">
        <Bot size={20} aria-hidden />
        Connect your AI agent
      </a>
      <WeekView calls={calls} now={now} onOpen={setOpenId} />
      <Button variant="secondary" className="w-full" onClick={onEdit}>
        <Pencil size={18} aria-hidden />
        Edit schedule
      </Button>
      {!ringsInBrowser && (
        <a {...PARENT_LINK} className="mx-auto flex min-h-12 w-fit items-center px-3 text-sm text-muted underline-offset-4 hover:underline">
          Open the parent's phone
        </a>
      )}
      <AnimatePresence>{open && <CallSheet call={open} name={setup.parent_name} onClose={() => setOpenId(null)} />}</AnimatePresence>
    </main>
  )
}
