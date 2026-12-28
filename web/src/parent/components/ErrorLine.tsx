import type { LucideIcon } from 'lucide-react'

export interface ShownError {
  Icon: LucideIcon
  text: string
}

/** One plain line about a failure; renders nothing when there is none. */
export default function ErrorLine({ error }: { error: ShownError | null }) {
  return (
    <p role="alert" className="empty:hidden">
      {error && (
        <span className="flex items-center gap-3 rounded-[10px] bg-white/10 px-4 py-3 text-left text-lg text-amber-200">
          <error.Icon aria-hidden className="size-7 shrink-0" />
          {error.text}
        </span>
      )}
    </p>
  )
}
