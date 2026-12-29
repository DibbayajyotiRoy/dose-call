import type { ComponentProps } from 'react'

import { BUTTON_CLASS, VARIANTS } from './buttonStyle'

interface Props extends ComponentProps<'button'> {
  variant?: keyof typeof VARIANTS
}

/** The app's only button: 48px tall at least. Its press and hover are in index.css, with every other button's. */
export default function Button({ variant = 'primary', className = '', type = 'button', ...props }: Props) {
  return <button type={type} className={`${BUTTON_CLASS} disabled:cursor-default disabled:opacity-55 ${VARIANTS[variant]} ${className}`} {...props} />
}
