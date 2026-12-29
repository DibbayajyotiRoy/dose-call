import { Phone, PhoneCall, Play, UserRoundPen } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'

import { api, isGuest, type Call, type Setup, type Stopped } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { BUTTON_CLASS, VARIANTS } from '../ui/buttonStyle'
import Bubble from '../ui/Bubble'
import Capsule from '../ui/Capsule'
import { isLive, STATE_LABELS } from '../ui/callState'
import { clock, dateKey, daysAgo } from '../ui/format'
import { headline, liveLine, ranOut, untilWhen } from './headline'
import StopCalls from './StopCalls'
import { useLive } from './useLive'
import { dayDoses, dueAt, nextTime, scheduleTimes } from './week'

// one tab for the sample's phone, reused from call to call
const PHONE_TAB = 'dose-call-phone'

interface Props {
  setup: Setup
  phoneCalls: boolean | null
  justSetUp: boolean
  now: Date
  calls: Call[]
  loaded: boolean
  urgent: Call | undefined // shown until it is opened or a later call is answered
  onCalled: () => Promise<void>
  onHear: (id: number) => void
  onOpen: (id: number) => void
  onEdit: () => void
  onStopped: (stopped: Stopped | null) => void
  children: ReactNode // the note, in the row under the buttons
}

/** The answer in a sentence, then the one big action: ring the parent now. During a call, the call. */
export default function CallNowCard({ setup, phoneCalls, now, calls, loaded, urgent, onCalled, onHear, onOpen, onEdit, onStopped, children }: Props) {
  const name = setup.parent_name
  const phoneRings = setup.phone !== '' && phoneCalls !== false
  const times = scheduleTimes(setup)
  const next = nextTime(times, now)
  const offHours = Boolean(next && (next.time < '07:00' || next.time > '22:30'))
  const needsNumber = Boolean(phoneCalls) && !isGuest && !setup.phone
  const onlyLooking = isGuest && phoneCalls !== false // calls ring real phones, and a sample has none
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const [left, setLeft] = useState<number | null>(null)
  const status = useRef<HTMLDivElement>(null)
  const call = calls.find(isLive)
  const { answered, seconds } = useLive(call)
  const busy = starting || Boolean(call)
  const ringing = !answered && !ranOut(call, answered, seconds)
  const today = dateKey(daysAgo(0))
  const latest = calls.find((c) => c.date === today)
  const finished = calls.find((c) => c.date === today && !isLive(c))

  // asked again after each try and each new call, scheduled ones included
  useEffect(() => {
    if (phoneRings && !starting) api.me().then((me) => setLeft(me.phone_calls_left_today), () => {})
  }, [phoneRings, starting, calls.length])

  const phonePage = `/parent?person=${setup.person ?? '1'}`

  async function callNow() {
    // the sample's visitor answers too: open the phone inside the tap, before anything is awaited
    const tab = isGuest ? window.open(phonePage, PHONE_TAB) : null
    setStarting(true)
    setError('')
    requestAnimationFrame(() => status.current?.focus()) // the button gives way to the call's status
    try {
      await api.callNow()
      await onCalled()
    } catch (failure) {
      tab?.close()
      setError((failure as Error).message)
    } finally {
      setStarting(false)
    }
  }

  const { title, again } = urgent ? { title: `Call ${name.length > 10 ? 'them' : name} now.\nIt may be urgent.`, again: '' } : busy ? { title: liveLine(name, call, answered, seconds), again: '' } : needsNumber ? { title: `Set up ${name}'s profile.`, again: '' } : setup.stopped ? { title: `Calls to ${name} are stopped.`, again: untilWhen(setup.stopped) } : loaded ? headline(name, calls, times, now, today) : { title: 'Checking on today…', again: '' }
  // the server's words about the latest call, unless the headline already says them
  // a dose taken needs no more words. Kept, unseen, during a call so nothing below it moves.
  const said = urgent ? (urgent.message ? urgent : undefined) : finished?.status === 'done' && finished.outcome !== 'taken' && finished.message && !title.includes(finished.message) ? finished : undefined
  const heard = urgent ?? latest
  const dial = urgent && setup.phone // their own number to ring, when there is one
  const page = (
    <a href={phonePage} target="_blank" rel="noopener" className="inline-block font-medium text-ink underline underline-offset-4">
      {name}'s phone page
    </a>
  )
  const few = phoneRings && left !== null && left <= 2 ? `${left} ${left === 1 ? 'call' : 'calls'} left today.` : ''
  // a line under the headline only when there is something to know or do
  let hint: ReactNode = ''
  if (busy) {
    if (!isGuest && call && call.channel !== 'phone') hint = <>Keep this page open. {name} answers on {page}.</>
  } else if (!isGuest && loaded) {
    const warning = again || (phoneRings && offHours ? 'We only call from 7 AM to 10:30 PM. Please change the time.' : '')
    hint = !again && phoneCalls === false ? <>Rings on {page}.</> : [warning, few].filter(Boolean).join(' ')
  }

  return (
    // on a phone its two halves stand apart: the answer above the week, the buttons under it
    <section aria-label="Today" className="flex h-full flex-col max-lg:contents">
      {/* room is always held, so a new sentence does not move the button */}
      <div className={urgent ? '' : 'flex items-center gap-3 lg:min-h-24'}>
        <div className="min-w-0 flex-1">
          <h1 key={title} aria-live="polite" className={`enter text-xl leading-tight text-balance wrap-break-word lg:text-[1.875rem] ${urgent ? 'font-semibold whitespace-pre-line text-problem' : 'font-medium text-ink/80 max-lg:text-center'} ${title.length > 48 ? 'line-clamp-3' : ''}`}>
            {/* keyed, so a new answer settles in rather than flicking over */}
            <span key={title} className={`block ${loaded ? 'enter' : 'late'}`}>
              {title.replace(/ (?=[AP]M\b)/g, '\u00a0')}
            </span>
          </h1>
          {needsNumber && !busy && !urgent && <p className="mt-2 text-[0.875rem] leading-snug text-muted">Add a phone number and check the medicines. Then we can call.</p>}
          {!needsNumber && !urgent && hint && <p className="mt-1 text-[0.875rem] leading-snug text-muted text-pretty">{hint}</p>}
          {said && (
            <button type="button" onClick={() => onOpen(said.id)} className={`mt-1 block min-h-11 w-full cursor-pointer rounded-lg text-left leading-snug ${busy && !urgent ? 'invisible' : ''}`}>
              <span className={`wrap-break-word ${urgent ? 'line-clamp-3' : 'line-clamp-2'}`}>{said.message}</span>
            </button>
          )}
        </div>
        {/* the call, in motion; never beside an emergency */}
        {!urgent && busy && !ranOut(call, answered, seconds) && <Capsule mood={answered ? 'talking' : 'ringing'} className="-my-2 -mr-1 size-26 shrink-0 lg:-my-3 lg:-mr-2 lg:size-36" />}
      </div>
      {/* a laptop has the room: today, dose by dose */}
      {!busy && !urgent && !needsNumber && (
        <ul aria-label="Today's doses" className="enter mt-5 hidden divide-y divide-line border-y border-line lg:block">
          {dayDoses(setup, calls, now, now)
            .filter((dose) => !dose.other)
            .map((dose) => (
              <li key={dose.time} className="flex h-11 items-center gap-3 text-[0.9375rem]">
                {dose.state ? <Bubble state={dose.state} className="size-5" /> : <span aria-hidden className="size-5 rounded-full border-2 border-line" />}
                <span className="w-16 shrink-0 font-medium tabular-nums">{clock(dose.time)}</span>
                <span className="min-w-0 flex-1 truncate text-muted first-letter:uppercase">{dueAt(setup, dose.time)}</span>
                <span className="shrink-0 text-[0.8125rem] text-muted">{dose.state ? STATE_LABELS[dose.state] : 'Later'}</span>
              </li>
            ))}
        </ul>
      )}
      {/* on a laptop the actions sit at the panel's foot, above the note */}
      <div className="max-lg:order-1 lg:mt-auto">
        {dial && (
          <a href={`tel:${dial.replace(/[ -]/g, '')}`} className={`${BUTTON_CLASS} mt-3 min-h-12 w-full wrap-break-word ${VARIANTS.primary}`}>
            <Phone size={20} className="shrink-0" aria-hidden />
            {name.length > 10 ? 'Phone them yourself' : `Phone ${name} yourself`}
          </a>
        )}
        {busy ? (
          // the call takes the button's place, at the button's size
          <div ref={status} tabIndex={-1} className={`enter flex items-center justify-center gap-3 rounded-[10px] bg-accent font-medium ${dial ? 'mt-2 h-12' : 'mt-3 h-12'}`}>
            <PhoneCall size={20} className={`shrink-0 ${answered ? 'motion-safe:animate-pulse' : ringing ? 'ring-shake' : ''}`} aria-hidden />
            {/* each new state slides in */}
            <span key={answered ? 'talking' : ringing ? 'ringing' : 'checking'} className="enter">{answered ? 'Talking' : ringing ? 'Ringing' : 'Checking'}</span>
            <span role="timer" aria-label={answered ? 'Time on the call' : 'Time since we called'} className="text-xl font-semibold tabular-nums">
              {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}
            </span>
          </div>
        ) : onlyLooking ? (
          <Button className="mt-3 min-h-12 w-full" onClick={() => void api.logOut()}>
            <Phone size={20} className="shrink-0" aria-hidden />
            Sign up to call your family
          </Button>
        ) : needsNumber && !urgent ? (
          <Button className="mt-3 min-h-12 w-full" onClick={onEdit}>
            <UserRoundPen size={20} className="shrink-0" aria-hidden />
            {name.length > 10 ? 'Set up profile' : `Set up ${name}`}
          </Button>
        ) : (
          /* in an emergency, never let the AI's call pass for ringing them yourself */
          /* call, stop and note: one slim row */
          <div className={`enter flex flex-wrap gap-2 ${dial ? 'mt-2' : 'mt-3'}`}>
            <Button variant={urgent ? 'secondary' : 'primary'} className="min-h-10! min-w-0 flex-[2_1_auto] gap-1.5! px-2.5! text-[0.875rem] whitespace-nowrap" onClick={callNow} aria-label={urgent ? undefined : `Call ${name} now`}>
              <Phone size={16} className="shrink-0" aria-hidden />
              {urgent ? 'Send the AI call' : name.length > 10 ? 'Call now' : `Call ${name} now`}
            </Button>
            {!isGuest && !urgent && <StopCalls name={name} stopped={setup.stopped ?? null} onChange={onStopped} />}
            <div className="min-w-0 flex-auto *:w-full [&>section>button]:w-full [&>section>button]:justify-center! [&>section>button]:ring-1 [&>section>button]:ring-inset [&>section>button]:ring-line">{children}</div>
          </div>
        )}
        {/* the small things, in one quiet row */}
        <div className="-mx-3 mt-1 flex flex-wrap items-center gap-x-2 empty:hidden lg:-mb-3">
          {(busy || onlyLooking || (needsNumber && !urgent)) && <div className="min-w-0 flex-1">{children}</div>}
          {!busy && !(needsNumber && !urgent) && heard?.has_recording && (
            <Button variant="quiet" className="mx-3 mt-1 min-h-9! basis-full gap-1.5! text-[0.875rem] ring-1 ring-inset ring-line lg:mb-3" onClick={() => onHear(heard.id)}>
              <Play size={16} aria-hidden />
              Hear the call
            </Button>
          )}
          {busy && (urgent || (isGuest && !answered)) && (
            <p className="basis-full px-3 text-[0.875rem] leading-snug text-muted text-pretty">
              {urgent && (
                <>
                  {liveLine(name, call, answered, seconds)} {hint}
                </>
              )}
              {/* also the way in when the browser blocked the new tab; not during the call, it would reload it */}
              {isGuest && !answered && (
                <a href={phonePage} target={PHONE_TAB} className="flex min-h-11 items-center font-medium text-ink underline underline-offset-4">
                  Open {name}'s phone
                </a>
              )}
            </p>
          )}
        </div>
      </div>
      {error && (
        <div className="mt-2">
          <Banner>{error}</Banner>
        </div>
      )}
    </section>
  )
}
