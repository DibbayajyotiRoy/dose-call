import { useEffect, useState } from 'react'

import { api, type CallDetail, type CallEvent, type Diagnosis } from '../api'

export interface Trace {
  call: CallDetail
  events: CallEvent[]
  diagnosis: Diagnosis
}

// English translations are written a few seconds after a call ends.
const RETRY_MS = 3000
const RETRIES = 5

const awaitingEnglish = ({ status, transcript }: CallDetail) =>
  (status === 'done' || status === 'unanswered') && transcript.some((line) => line.role === 'parent' && line.text && !line.en)

/** The trace of one call; fetched again when `version` (e.g. its status) changes. */
export function useTrace(id: number, version: string) {
  const [trace, setTrace] = useState<Trace | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let current = true
    let timer = 0
    let left = RETRIES
    const load = () =>
      api.trace(id).then(
        (result) => {
          if (!current) return
          setTrace(result)
          setError('')
          if (left-- > 0 && awaitingEnglish(result.call)) timer = window.setTimeout(load, RETRY_MS)
        },
        (failure: Error) => current && setError(failure.message),
      )
    void load()
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [id, version])

  return { trace, error }
}
