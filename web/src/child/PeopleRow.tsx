import { Pencil, PhoneCall, Plus } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'

import type { Person } from '../api'
import Avatar from '../ui/Avatar'
import { urgentNow } from './useUrgent'

interface Props {
  people: Person[]
  max: number
  current: string
  onPick: (id: string) => void
  onAdd: () => void
  onEdit: () => void
}

const MARK = 'absolute -top-1 -right-1.5 grid size-4 place-items-center rounded-full ring-2 ring-white'

/** Who is being looked at, and the others. Under the name of the app on a phone, beside it when wide. */
export default function PeopleRow({ people, max, current, onPick, onAdd, onEdit }: Props) {
  const alone = people.length === 1
  const reduced = useReducedMotion()
  // one person stays small and in a line; more stand avatar over name, so five fit a narrow phone
  const item = `relative flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-[10px] leading-tight md:flex-row md:gap-2 md:py-1.5 md:pl-2 md:text-base ${alone ? 'gap-2 pr-8 pl-2 md:pr-8' : 'flex-col gap-0.5 px-1 py-1 text-[0.875rem] md:pr-7'}`
  return (
    <nav aria-label="People" className="isolate order-last min-w-0 basis-full md:order-none md:flex-1 md:basis-0">
      {/* on a phone two and a bit fit: the cut-off one says there are more, and the row slides */}
      <ul className="slim-scroll flex gap-1 overflow-x-auto py-1 md:justify-center md:overflow-visible">
        {people.map((person) => {
          const on = person.id === current
          return (
            <li key={person.id} className={`relative flex min-w-0 ${alone ? '' : 'min-w-[36%] flex-1 md:max-w-44 md:min-w-0 md:flex-initial'}`}>
              <button type="button" aria-current={on ? 'true' : undefined} onClick={(event) => (event.currentTarget.scrollIntoView({ block: 'nearest', inline: 'nearest' }), onPick(person.id))} className={`${item} w-full ${on && !alone ? 'pr-[34%]! md:pr-7!' : ''} ${on ? 'font-medium' : 'text-muted hover:bg-foil hover:text-ink'}`}>
                {/* one white plate, which slides to whoever is picked */}
                {on && <motion.span aria-hidden layoutId="picked" transition={reduced ? { duration: 0 } : { type: 'spring', bounce: 0, duration: 0.2 }} className="absolute inset-0 -z-10 rounded-[10px] bg-white shadow-panel" />}
                <span className="relative flex shrink-0 rounded-full">
                  <Avatar relation={person.relation} size={28} />
                  {urgentNow(person) ? (
                    <span className={`${MARK} bg-problem text-[0.875rem] font-semibold leading-none text-white`}>
                      <span aria-hidden>!</span>
                      <span className="sr-only">May need help.</span>
                    </span>
                  ) : (
                    person.live && (
                      <span className={`${MARK} bg-accent`}>
                        <PhoneCall size={10} strokeWidth={3} aria-hidden />
                        <span className="sr-only">On a call.</span>
                      </span>
                    )
                  )}
                </span>
                <span className="relative max-w-full truncate">{person.name || 'New'}</span>
              </button>
              {/* the picked one can be edited: beside the button and over its plate, never inside it */}
              {on && (
                <button type="button" onClick={onEdit} aria-label={`Edit ${person.name || 'them'}`} className={`enter absolute inset-y-0 right-0 flex min-h-11 cursor-pointer items-center justify-center rounded-r-[10px] text-muted hover:bg-foil hover:text-ink md:w-7 md:rounded-[10px] md:border-0 md:hover:bg-transparent ${alone ? 'w-11' : 'my-1.5 w-1/3 min-w-11 border-l border-line md:my-0 md:min-w-0'}`}>
                  <Pencil size={16} aria-hidden />
                </button>
              )}
            </li>
          )
        })}
        {people.length < max && (
          <li className="flex shrink-0">
            <button type="button" onClick={onAdd} aria-label="Add a person" className={`${item} ${alone ? '!pr-3' : 'md:!pr-3'} text-muted hover:bg-foil hover:text-ink`}>
              <span className="add-mark grid size-7 place-items-center rounded-full bg-foil">
                <Plus size={18} aria-hidden />
              </span>
              Add
            </button>
          </li>
        )}
      </ul>
    </nav>
  )
}

/** Someone who is not on screen may need help: said in words, one tap away. */
export function UrgentElsewhere({ person, onPick }: { person: Person; onPick: (id: string) => void }) {
  return (
    <div role="alert">
      <button type="button" onClick={() => onPick(person.id)} className="flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-[10px] bg-white px-3 text-left font-medium text-problem shadow-panel hover:bg-problem-soft">
        <span aria-hidden className="grid size-5 shrink-0 place-items-center rounded-full bg-problem text-[0.875rem] font-semibold leading-none text-white">
          !
        </span>
        <span className="min-w-0 truncate">{person.name}</span>
        <span className="-ml-1 shrink-0"> may need help.</span>
        <span className="ml-auto shrink-0 pl-2 text-ink">Open</span>
      </button>
    </div>
  )
}
