import { useEffect, useState } from 'react'

import { api } from '../api'

/** A line about the week, asked for again only when a call has finished. Silent when there is none. */
export default function Summary({ finished }: { finished: string }) {
  const [summary, setSummary] = useState<string | null>(null)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    let current = true
    api.weekSummary().then(
      (result) => current && setSummary(result.summary),
      () => current && setSummary(null),
    )
    return () => {
      current = false
    }
  }, [finished])

  if (!summary) return null
  return (
    <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="enter mt-1 block min-h-11 w-full cursor-pointer rounded-lg px-1 text-left text-[0.875rem] leading-snug text-muted hover:text-ink">
      <span className={open ? 'block' : 'line-clamp-2'}>{summary}</span>
    </button>
  )
}
