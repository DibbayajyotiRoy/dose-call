import type { TagState } from './callState'

/* One bubble of a medicine strip. Shape and mark differ, not only colour. */
const LOOKS: Record<TagState, string> = {
  taken: 'bg-taken text-white',
  problem: 'bg-problem text-white',
  unanswered: 'bg-unanswered text-white',
  ended_early: 'bg-unanswered text-white',
  not_yet: 'border-2 border-ink bg-white bg-[linear-gradient(to_top,var(--color-ink)_50%,transparent_50%)]',
  calling: 'border-2 border-ink bg-white text-ink motion-safe:animate-pulse',
  upcoming: 'border-2 border-edge bg-[#cdd3da] shadow-[inset_0_0_0_3px_white]',
  starts_tomorrow: 'border-2 border-dashed border-edge',
  none: 'border-2 border-dashed border-edge',
}

const MARKS: Partial<Record<TagState, string>> = {
  taken: 'M5 12.5l4.5 4.5L19 7.5',
  problem: 'M12 5.5v8M12 18v.5',
  unanswered: 'M6.5 12h11',
  ended_early: 'M6.5 12h11',
  calling: 'M6 12h.5M11.75 12h.5M17.5 12h.5',
}

export default function Bubble({ state, className = 'size-8' }: { state: TagState; className?: string }) {
  return (
    <span aria-hidden className={`grid shrink-0 place-items-center rounded-full ${LOOKS[state]} ${className}`}>
      {MARKS[state] && (
        <svg viewBox="0 0 24 24" className="size-3/4" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round">
          <path d={MARKS[state]} />
        </svg>
      )}
    </span>
  )
}
