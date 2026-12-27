import { useEffect, useState } from 'react'

import type { Call, Person } from '../api'

const STORE = 'dose-call-seen-urgent'
const mark = (call: Pick<Call, 'id' | 'created_at'>) => `${call.id} ${call.created_at}`

/** Whether this urgent call has been opened on this device. */
const seenUrgent = (call: Pick<Call, 'id' | 'created_at'>) => (localStorage.getItem(STORE) ?? '').split(',').includes(mark(call))

export const urgentNow = (person: Person) => person.urgent !== null && !seenUrgent(person.urgent)

/** Someone not on screen who may need help, the first if several. */
export const urgentElsewhere = (people: Person[], current: string) => people.find((person) => person.id !== current && urgentNow(person))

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
