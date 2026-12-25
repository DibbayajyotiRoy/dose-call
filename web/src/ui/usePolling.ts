import { useEffect, useRef } from 'react'

/** Runs `task` now, then every `ms` while the tab is visible, and again when it becomes visible. */
export function usePolling(task: () => unknown, ms: number) {
  const latest = useRef(task)
  useEffect(() => {
    latest.current = task
  })
  useEffect(() => {
    const run = () => {
      if (!document.hidden) latest.current()
    }
    latest.current()
    const timer = window.setInterval(run, ms)
    document.addEventListener('visibilitychange', run)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', run)
    }
  }, [ms])
}
