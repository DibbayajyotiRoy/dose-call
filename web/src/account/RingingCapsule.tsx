import { useEffect, useRef, useState } from 'react'

// only where it fits without scrolling; elsewhere three.js is not even downloaded
const ROOM = '(min-width: 64rem) and (min-height: 45rem), (max-width: 63.99rem) and (min-height: 46rem)'
const AFTER_MS = 200 // the page first

/** The logo in 3D, ringing. Decoration only: without WebGL its place closes up. */
export default function RingingCapsule() {
  const box = useRef<HTMLDivElement>(null)
  const [shown, setShown] = useState(() => window.matchMedia(ROOM).matches)
  const [drawn, setDrawn] = useState(false)

  useEffect(() => {
    if (!shown) return
    let stop: (() => void) | undefined
    let gone = false
    const timer = setTimeout(async () => {
      try {
        const { capsuleScene } = await import('./capsuleScene')
        if (gone || !box.current) return
        stop = capsuleScene(box.current, window.matchMedia('(prefers-reduced-motion: reduce)').matches)
        setDrawn(true)
      } catch (failure) {
        console.warn('no 3D capsule', failure)
        if (!gone) setShown(false)
      }
    }, AFTER_MS)
    return () => {
      gone = true
      clearTimeout(timer)
      stop?.()
    }
  }, [shown])

  if (!shown) return null
  return <div ref={box} aria-hidden className={`h-18 w-full overflow-hidden [@media(min-height:52rem)]:h-32 transition-opacity duration-500 lg:-ml-14 lg:h-48! lg:w-80 ${drawn ? '' : 'opacity-0'}`} />
}
