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
    <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="mt-6 block md:mt-2 min-h-11 w-full cursor-pointer text-left leading-snug">
      <span className={open ? 'block' : 'line-clamp-2 lg:line-clamp-4'}>{summary}</span>
    </button>
  )
}
