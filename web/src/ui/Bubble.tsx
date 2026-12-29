import type { TagState } from './callState'

/* One bubble of a medicine strip. Shape and mark differ, not only colour. */
const LOOKS: Record<TagState, string> = {
  taken: 'bg-taken text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.25),0_1px_2px_rgb(0_0_0/0.12)]', // a solid badge, the one mark the eye should find first
  problem: 'bg-problem text-white',
  unanswered: 'bg-line text-unanswered',
  ended_early: 'bg-line text-unanswered',
  not_yet: 'border-[1.5px] border-ink bg-white bg-[linear-gradient(to_top,var(--color-ink)_50%,transparent_50%)]',
  calling: 'bg-accent text-ink motion-safe:animate-pulse',
  upcoming: 'border-[1.5px] border-edge/70',
  starts_tomorrow: 'border-[1.5px] border-dashed border-edge/70',
  none: 'border-[1.5px] border-dashed border-edge/70',
}

const MARKS: Partial<Record<TagState, string>> = {
  taken: 'M7 12.6l3.4 3.4L17 8.6',
  problem: 'M12 5.5v8M12 18v.5',
  unanswered: 'M6.5 12h11',
  ended_early: 'M6.5 12h11',
  calling: 'M6 12h.5M11.75 12h.5M17.5 12h.5',
}

export default function Bubble({ state, className = 'size-8' }: { state: TagState; className?: string }) {
  return (
    <span aria-hidden className={`grid shrink-0 place-items-center rounded-full ${LOOKS[state]} ${className}`}>
      {MARKS[state] && (
        <svg viewBox="0 0 24 24" className="size-3/4" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
          <path d={MARKS[state]} />
        </svg>
      )}
    </span>
  )
}
