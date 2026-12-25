import { useCallback, useState } from 'react'

import { api, type Call } from '../api'
import { usePolling } from '../ui/usePolling'

const POLL_MS = 5000

/** The last seven days of calls, newest first, kept fresh while the tab is visible. */
export function useWeek() {
  const [calls, setCalls] = useState<Call[]>([])
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    try {
      setCalls((await api.week()).calls)
      setError('')
    } catch (failure) {
      setError((failure as Error).message)
    }
  }, [])

  usePolling(refresh, POLL_MS)

  return { calls, error, refresh }
}
