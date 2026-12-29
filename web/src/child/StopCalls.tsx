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
const BESIDE = 'min-h-14 shrink-0 px-4! whitespace-nowrap'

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
          <Play size={18} aria-hidden />
          Start calls
        </Button>
      ) : (
        <Button key="stop" variant="secondary" className={`enter ${BESIDE}`} onClick={() => setAsking(true)}>
          <CirclePause size={18} aria-hidden />
          Stop calls
        </Button>
      )}
      {error && !asking && (
        <div className="basis-full">
          <Banner>{error}</Banner>
        </div>
      )}
      <AnimatePresence>
        {asking && (
          <Sheet title={`Stop calls to ${name}?`} onClose={() => setAsking(false)}>
            <div className="space-y-2 p-px">
              {CHOICES.map(([label, days]) => (
                <Button key={label} variant="secondary" className="min-h-14 w-full" disabled={busy} onClick={() => void send(() => api.stopCalls(days))}>
                  {label}
                </Button>
              ))}
            </div>
            <p className="text-[0.875rem] text-muted">We won't call at medicine times. You can still tap Call now.</p>
            {error && <Banner>{error}</Banner>}
          </Sheet>
        )}
      </AnimatePresence>
    </>
  )
}
