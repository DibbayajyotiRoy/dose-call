import { useCallback, useRef, useState } from 'react'

import { api, type Person } from '../api'
import { usePolling } from '../ui/usePolling'

/** Everyone on the account, kept fresh while the tab is visible; faster during anyone's call. */
export function usePeople() {
  const [list, setList] = useState<{ max: number; people: Person[] } | null>(null)
  const [error, setError] = useState('')
  const asked = useRef(0)
  const shown = useRef(0)

  const refresh = useCallback(async () => {
    const mine = (asked.current += 1)
    try {
      const answer = await api.people()
      if (mine <= shown.current) return // older than what is on screen
      shown.current = mine
      setList(answer)
      setError('')
    } catch (failure) {
      if (mine > shown.current) setError((failure as Error).message)
    }
  }, [])

  /** A change made here shows at once, and answers asked before it are out of date. */
  const change = useCallback((edit: (people: Person[]) => Person[]) => {
    shown.current = asked.current
    setList((now) => now && { ...now, people: edit(now.people) })
  }, [])

  usePolling(refresh, list?.people.some((person) => person.live) ? 3000 : 10_000)

  return { people: list?.people, max: list?.max ?? 5, error, refresh, change }
}
