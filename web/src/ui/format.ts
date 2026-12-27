/** "YYYY-MM-DD HH:MM:SS" -> Date in local time. */
export const parseStamp = (stamp: string) => new Date(stamp.replace(' ', 'T'))

/** "20:00" -> "8:00 pm" in the reader's locale. */
export function clock(time: string) {
  return new Date(`2000-01-01T${time}`).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
}

export function dateKey(date: Date) {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function daysAgo(offset: number) {
  const now = new Date()
  return new Date(now.getFullYear(), now.getMonth(), now.getDate() - offset)
}

/** "Today", "Yesterday" or the weekday, for a YYYY-MM-DD key. */
export function dayName(key: string) {
  if (key === dateKey(daysAgo(0))) return 'Today'
  if (key === dateKey(daysAgo(1))) return 'Yesterday'
  return new Date(`${key}T00:00`).toLocaleDateString(undefined, { weekday: 'long' })
}

export const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`

/** "9 AM" rather than "9:00 AM", for sentences. */
export const shortClock = (time: string) => clock(time).replace(':00', '')
