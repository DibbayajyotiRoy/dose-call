import { useLayoutEffect, useRef, useState } from 'react'

import type { Mood } from './capsuleScene'

const AFTER_MS = 200 // the page first

let loaded: typeof import('./capsuleScene') | undefined

interface Props {
  mood: Mood
  className: string // its size
  room?: string // a media query: where it is false, three.js is not even downloaded
}

/** The logo in 3D. Decoration only: without WebGL its place closes up. */
export default function Capsule({ mood, className, room }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const [shown, setShown] = useState(() => !room || window.matchMedia(room).matches)
  const [drawn, setDrawn] = useState(Boolean(loaded))

  useLayoutEffect(() => {
    if (!shown || !box.current) return
    if (loaded) return loaded.show(box.current)
    let hide: (() => void) | undefined
    let gone = false
    const timer = setTimeout(async () => {
      try {
        loaded = await import('./capsuleScene')
        if (gone || !box.current) return
        hide = loaded.show(box.current)
        setDrawn(true)
      } catch (failure) {
        console.warn('no 3D capsule', failure)
        if (!gone) setShown(false)
      }
    }, AFTER_MS)
    return () => {
      gone = true
      clearTimeout(timer)
      hide?.()
    }
  }, [shown])

  useLayoutEffect(() => {
    if (drawn) loaded?.setMood(mood)
    return () => loaded?.setMood('resting') // whoever is left turns quietly
  }, [drawn, mood])

  if (!shown) return null
  return <div ref={box} aria-hidden className={`overflow-hidden transition-opacity duration-500 ${className} ${drawn ? '' : 'opacity-0'}`} />
}
