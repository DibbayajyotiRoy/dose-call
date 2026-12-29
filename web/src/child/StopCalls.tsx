import { AnimatePresence } from 'motion/react'
import { CirclePause, Play } from 'lucide-react'
import { useState } from 'react'

import { api, type Stopped } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Sheet from '../ui/Sheet'

const CHOICES: [string, number | null][] = [
  ['For today', 1],
  ['For a week', 7],
  ['Until I start again', null],
]

// beside the Call button, at its height
const BESIDE = 'min-h-10! min-w-0 flex-auto gap-1.5! px-2.5! text-[0.875rem] whitespace-nowrap'

/** Stops the daily calls to one person, or starts them again. */
export default function StopCalls({ name, stopped, onChange }: { name: string; stopped: Stopped | null; onChange: (stopped: Stopped | null) => void }) {
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function send(work: () => Promise<{ stopped: Stopped | null }>) {
    setBusy(true)
    setError('')
    try {
      onChange((await work()).stopped)
      setAsking(false)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      {stopped ? (
        <Button key="start" variant="secondary" className={`enter ${BESIDE}`} disabled={busy} aria-label="Start calls again" onClick={() => void send(api.startCalls)}>
          <Play size={16} aria-hidden />
          Start
        </Button>
      ) : (
        <Button key="stop" variant="secondary" className={`enter ${BESIDE}`} aria-label="Stop calls" onClick={() => setAsking(true)}>
          <CirclePause size={16} aria-hidden />
          Stop
        </Button>
      )}
      {error && !asking && (
        <div className="order-last basis-full">
          <Banner>{error}</Banner>
        </div>
      )}
      <AnimatePresence>
        {asking && (
          <Sheet title={`Stop calls to ${name}?`} onClose={() => setAsking(false)}>
            <p className="text-pretty text-muted">No calls at medicine times. Call now still works.</p>
            <div className="space-y-2 p-px">
              {CHOICES.map(([label, days]) => (
                <Button key={label} variant="secondary" className="min-h-12 w-full" disabled={busy} onClick={() => void send(() => api.stopCalls(days))}>
                  {label}
                </Button>
              ))}
            </div>
            {error && <Banner>{error}</Banner>}
          </Sheet>
        )}
      </AnimatePresence>
    </>
  )
}
