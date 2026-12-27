import type { ReactNode } from 'react'

const TONES = {
  error: { style: 'border-problem text-problem', role: 'alert' },
  warning: { style: 'border-ink', role: 'alert' },
  info: { style: 'border-line', role: 'status' },
}

/** A message set off by a rule at its side. */
export default function Banner({ tone = 'error', children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  const { style, role } = TONES[tone]
  return (
    <div role={role} className={`border-l-4 py-1 pl-3 text-left leading-snug text-pretty ${style}`}>
      {children}
    </div>
  )
}
