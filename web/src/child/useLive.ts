import { useEffect, useState } from 'react'

import type { Call } from '../api'
import { parseStamp } from '../ui/format'

const TRUSTED_MS = 10 * 60_000

/** Where a call in progress has got to, and for how many seconds. */
export function useLive(call: Call | undefined) {
  const [now, setNow] = useState(() => Date.now())
  const [mark, setMark] = useState({ key: '', from: 0 })
  const answered = Boolean(call && (call.answered_at || call.status === 'active'))
  const key = call ? `${call.id}:${answered}` : ''

  const stamp = (answered ? call?.answered_at : call?.created_at) ?? ''
  useEffect(() => {
    if (!key) return
    const seen = Date.now()
    const ago = stamp ? seen - parseStamp(stamp).getTime() : 0
    // server and device clocks may disagree: then count from when this page first saw it
    const from = ago > 0 && ago < TRUSTED_MS ? seen - ago : seen
    const tick = () => {
      setMark({ key, from })
      setNow(Date.now())
    }
    tick()
    const timer = setInterval(tick, 1000)
    return () => clearInterval(timer)
  }, [key, stamp])

  return { answered, seconds: key && mark.key === key ? Math.max(0, Math.floor((now - mark.from) / 1000)) : 0 }
}
