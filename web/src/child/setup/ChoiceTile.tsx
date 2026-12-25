import type { LucideIcon } from 'lucide-react'

import Button from '../../ui/Button'

interface Props {
  icon: LucideIcon
  label: string
  hint: string
  primary?: boolean
  onClick: () => void
}

export default function ChoiceTile({ icon: Icon, label, hint, primary, onClick }: Props) {
  return (
    <Button variant={primary ? 'primary' : 'secondary'} className="min-h-40 flex-col rounded-3xl px-3 text-center" onClick={onClick}>
      <span className={`mb-1 grid size-14 place-items-center rounded-full ${primary ? 'bg-white/15' : 'bg-brand-soft text-brand-strong'}`}>
        <Icon size={28} aria-hidden />
      </span>
      <span>{label}</span>
      <span className={`text-sm font-normal ${primary ? 'text-white/85' : 'text-muted'}`}>{hint}</span>
    </Button>
  )
}
