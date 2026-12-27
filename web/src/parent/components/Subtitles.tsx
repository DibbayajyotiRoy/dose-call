import { User } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useRef } from 'react'

import Logo from '../../ui/Logo'
import type { Labels } from '../labels'
import type { Line } from '../useCallSession'

const LONG_LINE = 110 // characters; longer sentences are set smaller so they fit a phone

/** The newest line is the large one; the line before it steps back to leave room. */
function size(text: string, newest: boolean) {
  if (!newest) return 'text-[1rem]'
  return text.length > LONG_LINE ? 'text-[1.3rem] [@media(max-height:700px)]:text-[1.15rem]' : 'text-[1.6rem] [@media(max-height:700px)]:text-[1.3rem]'
}

function Bubble({ text, speaker, pending, newest, labels }: Line & { newest: boolean; labels: Labels }) {
  const agent = speaker === 'agent'
  const still = useReducedMotion()
  return (
    <motion.p
      initial={{ opacity: 0, y: still ? 0 : 12 }}
      animate={{ opacity: pending ? 0.75 : 1, y: 0 }}
      aria-hidden={pending} // only the finished sentence is announced
      className={`flex gap-3 rounded-xl px-4 py-3 text-left ${size(text, newest)} ${agent ? 'mr-3 bg-white/12 font-semibold' : 'ml-8 bg-foil font-medium text-ink'}`}
    >
      {agent ? (
        <span role="img" aria-label={labels.agentSaid} className="mt-1 grid size-5 shrink-0 place-items-center rounded-full bg-white">
          <Logo className="size-4" />
        </span>
      ) : (
        <User aria-label={labels.youSaid} className="mt-1 size-5 shrink-0 opacity-80" />
      )}
      {/* Indic text inherits the call's language; anything else is English. */}
      <span lang={/[\u0900-\u0D7F]/.test(text) ? undefined : 'en'} className="min-w-0 leading-normal wrap-anywhere">
        {text}
        {pending && '…'}
      </span>
    </motion.p>
  )
}

/** What was last said on each side, oldest first. */
export default function Subtitles({ lines, labels }: { lines: Line[]; labels: Labels }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // Scroll only this box (scrollIntoView would also shift the whole call screen). Clamped by the
    // browser: the newest line is shown whole, or from its first word if it is taller than the box.
    const newest = box.current?.firstElementChild?.lastElementChild
    if (box.current && newest instanceof HTMLElement) box.current.scrollTop = newest.offsetTop
  }, [lines])

  return (
    <div ref={box} aria-live="polite" className="relative min-h-0 w-full flex-1 overflow-y-auto">
      <div className="flex min-h-full flex-col justify-center gap-3 py-2">
        {lines.map((line, index) => (
          // A new agent sentence animates in; the parent's live subtitle updates in place.
          <Bubble key={line.speaker === 'agent' ? line.text : 'parent'} {...line} newest={index === lines.length - 1} labels={labels} />
        ))}
      </div>
    </div>
  )
}
