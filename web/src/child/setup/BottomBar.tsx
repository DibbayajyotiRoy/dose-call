import type { ReactNode } from 'react'

/** Keeps a step's main button in thumb's reach, clear of the home indicator. */
export default function BottomBar({ children }: { children: ReactNode }) {
  return <div className="sticky bottom-0 -mx-4 bg-gradient-to-t from-canvas from-70% to-transparent px-4 pb-[calc(0.75rem+env(safe-area-inset-bottom))] pt-5 sm:-mx-6 sm:px-6">{children}</div>
}
