import type { LucideIcon } from 'lucide-react'
import { motion } from 'motion/react'

const TONES = {
  answer: 'bg-call-answer text-white',
  end: 'bg-call-end text-white',
  plain: 'bg-white/15 text-white',
  active: 'bg-white text-call-bg',
}

interface Props {
  icon: LucideIcon
  label: string
  tone: keyof typeof TONES
  onPress: () => void
  pressed?: boolean
  iconClass?: string
}

/** A phone-app round button with its label underneath. */
export default function RoundButton({ icon: Icon, label, tone, onPress, pressed, iconClass = '' }: Props) {
  return (
    <div className="flex w-28 flex-col items-center gap-2">
      <motion.button
        type="button"
        onClick={onPress}
        aria-label={label}
        aria-pressed={pressed}
        whileTap={{ scale: 0.92 }}
        className={`grid size-20 place-items-center rounded-full ${TONES[tone]}`}
      >
        <Icon aria-hidden className={`size-9 ${iconClass}`} />
      </motion.button>
      <span aria-hidden className="text-base leading-normal font-medium text-balance wrap-break-word text-white/85">
        {label}
      </span>
    </div>
  )
}
