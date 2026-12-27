import { useCallback, useRef, useState } from 'react'

import { api, type Call } from '../api'
import { isLive } from '../ui/callState'
import { usePolling } from '../ui/usePolling'

const POLL_MS = 5000
const LIVE_POLL_MS = 2000

/** The last seven days of calls, newest first, kept fresh while the tab is visible; faster during a call. */
export function useWeek() {
  const [calls, setCalls] = useState<Call[]>([])
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)
  const asked = useRef(0)
  const shown = useRef(0)

  const refresh = useCallback(async () => {
    const mine = (asked.current += 1)
    try {
      const { calls } = await api.week()
      if (mine < shown.current) return // a slower, older answer must not undo a newer one
      shown.current = mine
      setCalls(calls)
      setError('')
      setLoaded(true)
    } catch (failure) {
      if (mine >= shown.current) setError((failure as Error).message)
    }
  }, [])

  usePolling(refresh, calls.some(isLive) ? LIVE_POLL_MS : POLL_MS)

  return { calls, loaded, error, refresh }
}
