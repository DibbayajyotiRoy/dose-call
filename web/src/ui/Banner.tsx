import { AlertCircle, Info } from 'lucide-react'
import type { ReactNode } from 'react'

const TONES = {
  error: { icon: AlertCircle, style: 'bg-problem-soft text-problem', role: 'alert' },
  warning: { icon: AlertCircle, style: 'bg-notyet-soft text-notyet', role: 'alert' },
  info: { icon: Info, style: 'bg-brand-soft text-brand-strong', role: 'status' },
}

export default function Banner({ tone = 'error', children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  const { icon: Icon, style, role } = TONES[tone]
  return (
    <div role={role} className={`flex items-start gap-3 rounded-2xl px-4 py-3 text-left text-[0.95rem] leading-snug ${style}`}>
      <Icon size={20} className="mt-px shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 text-pretty">{children}</div>
    </div>
  )
}
