import { motion, useReducedMotion, type HTMLMotionProps } from 'motion/react'

const VARIANTS = {
  primary: 'bg-brand text-white shadow-sm shadow-brand/30 hover:bg-brand-strong',
  secondary: 'bg-surface text-ink ring-1 ring-inset ring-line hover:bg-canvas',
  soft: 'bg-brand-soft text-brand-strong hover:brightness-95',
  quiet: 'text-brand-strong hover:bg-brand-soft',
  danger: 'text-problem hover:bg-problem-soft',
}

interface Props extends HTMLMotionProps<'button'> {
  variant?: keyof typeof VARIANTS
}

/** The app's only button: 48px tall at least, with a small press response. */
export default function Button({ variant = 'primary', className = '', type = 'button', ...props }: Props) {
  const reduced = useReducedMotion()
  return (
    <motion.button
      type={type}
      whileTap={reduced || props.disabled ? undefined : { scale: 0.97 }}
      className={`inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-2xl px-5 py-3 text-base font-semibold transition-[background-color,filter,opacity] disabled:cursor-default disabled:opacity-55 ${VARIANTS[variant]} ${className}`}
      {...props}
    />
  )
}
