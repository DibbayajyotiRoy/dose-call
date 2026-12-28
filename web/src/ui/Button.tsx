import { motion, useReducedMotion, type HTMLMotionProps } from 'motion/react'

import { BUTTON_CLASS, VARIANTS } from './buttonStyle'

interface Props extends HTMLMotionProps<'button'> {
  variant?: keyof typeof VARIANTS
}

/** The app's only button: 48px tall at least, with a small press response. */
export default function Button({ variant = 'primary', className = '', type = 'button', ...props }: Props) {
  const reduced = useReducedMotion()
  return (
    <motion.button
      type={type}
      whileTap={reduced || props.disabled ? undefined : { scale: 0.98 }}
      className={`${BUTTON_CLASS} transition-[background-color,color,opacity,scale] duration-150 disabled:cursor-default disabled:opacity-55 ${VARIANTS[variant]} ${className}`}
      {...props}
    />
  )
}
