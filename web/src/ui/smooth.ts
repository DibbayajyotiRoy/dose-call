import { flushSync } from 'react-dom'

/**
 * Change what is on screen with the browser's own transition: old fades out, new fades in, and
 * anything with a view-transition-name moves to its new place. index.css says how fast.
 * Where the browser cannot, or the person asked for less motion, it just changes.
 */
export function smooth(update: () => void) {
  if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return update()
  // `ready` rejects when a newer change overtakes this one; the update itself still ran
  document.startViewTransition(() => flushSync(update)).ready.catch(() => {})
}
