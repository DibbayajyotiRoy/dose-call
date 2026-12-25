import { useCallback, useEffect, useState } from 'react'

import { api, type Language, type Setup } from '../api'

/** The saved family and the languages on offer. */
export function useSetup() {
  const [setup, setSetup] = useState<Setup | null>(null)
  const [languages, setLanguages] = useState<Language[]>([])
  const [error, setError] = useState('')

  const load = useCallback(() => {
    Promise.all([api.getSetup(), api.languages()]).then(
      ([saved, offered]) => {
        setSetup(saved)
        setLanguages(offered)
        setError('')
      },
      (failure: Error) => setError(failure.message),
    )
  }, [])

  useEffect(load, [load])

  return { setup, setSetup, languages, error, reload: load }
}
