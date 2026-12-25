import type { ReactNode } from 'react'

export default function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-3xl bg-surface p-5 shadow-[0_1px_2px_rgb(28_37_41/0.05),0_8px_24px_-16px_rgb(28_37_41/0.18)] ring-1 ring-line/70 ${className}`}>
      {children}
    </div>
  )
}
