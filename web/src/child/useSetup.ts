import { useCallback, useEffect, useState } from 'react'

import { api, type Language, type Setup } from '../api'
import { prepareWeek } from './useWeek'

/** The chosen person's saved setup, and the languages on offer. `person` is already set in api.ts; `others` are loaded ahead, so switching is instant. */
export function useSetup(person: string, others: string[]) {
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

  const ready = Boolean(setups[person])
  const ahead = others.filter((id) => !setups[id]).join()
  useEffect(() => {
    if (!ready || !ahead) return
    for (const id of ahead.split(',')) {
      api.getSetup(id).then(
        (saved) => setSetups((all) => (all[id] ? all : { ...all, [id]: { ...saved, person: id } })),
        () => {}, // asked again when they are opened
      )
      prepareWeek(id)
    }
  }, [ready, ahead])

  return { setup: setups[person] ?? null, keep, forget, languages, error, reload: () => setTries((n) => n + 1) }
}
