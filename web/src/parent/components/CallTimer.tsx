import { useEffect, useState } from 'react'

import { formatDuration } from './formatDuration'

/** Running call time, like the phone app's. */
export default function CallTimer({ startedAt }: { startedAt: number }) {
  const [now, setNow] = useState(() => performance.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(performance.now()), 500)
    return () => clearInterval(timer)
  }, [])
  return <p className="text-lg text-white/75 tabular-nums">{formatDuration(now - startedAt)}</p>
}
