import type { ComponentProps } from 'react'

/** A white surface on the soft page. One idea per panel; never a panel inside a panel. */
export default function Panel({ className = '', ...props }: ComponentProps<'section'>) {
  return <section className={`min-w-0 rounded-2xl bg-white shadow-panel ${className}`} {...props} />
}
