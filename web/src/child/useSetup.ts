import { useCallback, useEffect, useState } from 'react'

import { api, type Language, type Setup } from '../api'

/** The chosen person's saved setup, and the languages on offer. `person` is already set in api.ts. */
export function useSetup(person: string) {
  // by person, so an answer that arrives after switching lands in its own place and never on screen
  const [setups, setSetups] = useState<Record<string, Setup>>({})
  const [languages, setLanguages] = useState<Language[]>([])
  const [error, setError] = useState('')
  const [tries, setTries] = useState(0)

  const keep = useCallback((id: string, setup: Setup) => setSetups((all) => ({ ...all, [id]: { ...setup, person: id } })), [])
  const forget = useCallback((id: string) => setSetups((all) => Object.fromEntries(Object.entries(all).filter(([key]) => key !== id))), [])

  useEffect(() => {
    if (!person) return
    let current = true
    Promise.all([api.getSetup(), api.languages()]).then(
      ([saved, offered]) => {
        keep(person, saved)
        setLanguages(offered)
        if (current) setError('')
      },
      (failure: Error) => current && setError(failure.message),
    )
    return () => {
      current = false
    }
  }, [person, tries, keep])

  return { setup: setups[person] ?? null, keep, forget, languages, error, reload: () => setTries((n) => n + 1) }
}
