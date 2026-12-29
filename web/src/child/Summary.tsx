import { AnimatePresence } from 'motion/react'
import { useEffect, useState } from 'react'

import { api } from '../api'
import Button from '../ui/Button'
import Sheet from '../ui/Sheet'

/** The week in words, a tap away, asked for again only when a call has finished. Silent when there is none. */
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
    <>
      <Button variant="secondary" className="enter mx-auto mt-2 flex! w-fit min-h-11! px-5! text-[0.875rem]" aria-haspopup="dialog" onClick={() => setOpen(true)}>
        Week summary
      </Button>
      <AnimatePresence>
        {open && (
          <Sheet title="This week" onClose={() => setOpen(false)}>
            <p className="leading-relaxed text-pretty">{summary}</p>
          </Sheet>
        )}
      </AnimatePresence>
    </>
  )
}
