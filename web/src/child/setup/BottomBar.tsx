import type { ReactNode } from 'react'

/** A step's main button: below the part that scrolls, so always in view and in thumb's reach. */
export default function BottomBar({ children }: { children: ReactNode }) {
  return <div className="shrink-0 border-t border-line p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] sm:px-6">{children}</div>
}
