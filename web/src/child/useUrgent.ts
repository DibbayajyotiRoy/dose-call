import { useEffect, useState } from 'react'

import type { Call } from '../api'

const STORE = 'dose-call-seen-urgent'
const mark = (call: Call) => `${call.id} ${call.created_at}`

/** The urgent call the child still has to act on: not opened yet, and no later call answered. `calls` are newest first. */
export function useUrgent(calls: Call[], opened: Call | undefined) {
  const [seen, setSeen] = useState(() => localStorage.getItem(STORE) ?? '')
  const openedMark = opened?.urgent ? mark(opened) : ''
  if (openedMark && !seen.split(',').includes(openedMark)) setSeen([...seen.split(',').slice(-20), openedMark].join(','))
  useEffect(() => localStorage.setItem(STORE, seen), [seen])

  const at = calls.findIndex((call) => call.urgent)
  const urgent = calls[at]
  if (!urgent || seen.split(',').includes(mark(urgent)) || calls.slice(0, at).some((call) => call.status === 'done')) return undefined
  return urgent
}
