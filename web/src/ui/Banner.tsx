import type { ReactNode } from 'react'

const TONES = {
  error: { style: 'bg-problem-soft text-problem', role: 'alert' },
  warning: { style: 'bg-foil', role: 'alert' },
  info: { style: 'bg-foil', role: 'status' },
}

/** A message set off by a soft fill. */
export default function Banner({ tone = 'error', children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  const { style, role } = TONES[tone]
  return (
    <div role={role} className={`rounded-[10px] px-3 py-2.5 text-left leading-snug text-pretty ${style}`}>
      {children}
    </div>
  )
}
