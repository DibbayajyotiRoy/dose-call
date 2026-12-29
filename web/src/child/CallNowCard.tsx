import { Phone, PhoneCall, Play, UserRoundPen } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { api, isGuest, type Call, type Setup, type Stopped } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import { BUTTON_CLASS, VARIANTS } from '../ui/buttonStyle'
import Capsule from '../ui/Capsule'
import { isLive } from '../ui/callState'
import { clock, dateKey, daysAgo } from '../ui/format'
import { headline, liveLine, ranOut, untilWhen } from './headline'
import StopCalls from './StopCalls'
import { useLive } from './useLive'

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
}

/** When the next scheduled call comes, "" with no daily times, and whether that is too early or late to ring a phone. */
function nextCall(times: string[], now: Date) {
  const later = times.find((time) => time > now.toTimeString().slice(0, 5))
  const time = later ?? times[0]
  const when = time ? `${later ? 'today' : 'tomorrow'} at ${clock(time)}` : ''
  return { when, offHours: Boolean(time && (time < '07:00' || time > '22:30')) }
}

/** The answer in a sentence, then the one big action: ring the parent now. During a call, the call. */
export default function CallNowCard({ setup, phoneCalls, justSetUp, now, calls, loaded, urgent, onCalled, onHear, onOpen, onEdit, onStopped }: Props) {
  const name = setup.parent_name
  const phoneRings = setup.phone !== '' && phoneCalls !== false
  const times = [...new Set(setup.medicines.flatMap((medicine) => medicine.times))].sort()
  const next = nextCall(times, now)
  const needsNumber = Boolean(phoneCalls) && !isGuest && !setup.phone
  const onlyLooking = isGuest && phoneCalls !== false // calls ring real phones, and a sample has none
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const [left, setLeft] = useState<number | null>(null)
  const status = useRef<HTMLDivElement>(null)
  const call = calls.find(isLive)
  const { answered, seconds } = useLive(call)
  const busy = starting || Boolean(call)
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
  // what to do while the call is on
  const how = isGuest ? (
    answered ? `You are ${name}, in the other tab.` : `Answer in the other tab, as ${name}.`
  ) : !call ? (
    'Starting the call.'
  ) : call.channel === 'phone' ? (
    ranOut(call, answered, seconds) ? 'Checking with the phone network. This takes up to 2 minutes.' : answered ? 'The answer shows here when they hang up.' : 'If they decline, it can take 2 minutes to show here.'
  ) : (
    <>
      Keep this page open. {name} answers on {page}.
    </>
  )

  return (
    <section aria-label="Today" className="flex h-full flex-col">
      {justSetUp && !urgent && <p className="mb-2 font-medium leading-snug">All set.</p>}
      {/* room is always held, so a new sentence does not move the button */}
      <div className={urgent ? '' : 'min-h-[5.5rem] lg:min-h-24'}>
        {/* the call, in motion; never beside an emergency */}
        {!urgent && <Capsule mood={!busy || ranOut(call, answered, seconds) ? 'resting' : answered ? 'talking' : 'ringing'} className="float-right -mt-1 -mr-1 ml-2 size-18 lg:-mt-2 lg:-mr-2 lg:size-24" />}
        <h1 aria-live="polite" className={`text-[1.5rem] font-semibold leading-tight text-balance wrap-break-word lg:text-[1.875rem] ${urgent ? 'whitespace-pre-line text-problem' : ''} ${title.length > 48 ? 'line-clamp-3' : ''}`}>
          {/* keyed, so a new answer settles in rather than flicking over */}
          <span key={title} className={`block ${loaded ? 'enter' : 'late'}`}>
            {title.replace(/ (?=[AP]M\b)/g, '\u00a0')}
          </span>
        </h1>
        {needsNumber && !busy && !urgent && <p className="mt-2 text-[0.875rem] leading-snug text-muted">Add a phone number and check the medicines. Then we can call.</p>}
        {!needsNumber && !urgent && (
          <p className="mt-1 text-[0.875rem] leading-snug text-muted text-pretty">
            {busy ? (
              how
            ) : !isGuest && loaded ? (
              <>
                {again || (title.startsWith('First call') ? null : next.when ? `${justSetUp && calls.length === 0 ? 'First' : 'Next'} call ${next.when}.` : 'You can still call right now.')}
                {!again && phoneCalls === false && <> Rings on {page}.</>}
                {!again && phoneRings && next.offHours && ' We only call from 7 AM to 10:30 PM. Please change the time.'}
                {phoneRings && left !== null && left <= 2 && (
                  <>
                    {' '}
                    {left} {left === 1 ? 'call' : 'calls'} left today.
                  </>
                )}
              </>
            ) : null}
          </p>
        )}
        {said && (
          <button type="button" onClick={() => onOpen(said.id)} className={`mt-1 block min-h-11 w-full cursor-pointer rounded-lg text-left leading-snug ${busy && !urgent ? 'invisible' : ''}`}>
            <span className={`wrap-break-word ${urgent ? 'line-clamp-3' : 'line-clamp-2'}`}>{said.message}</span>
          </button>
        )}
      </div>
      {/* on a laptop the actions sit at the panel's foot, above the note */}
      <div className="lg:mt-auto">
        {dial && (
          <a href={`tel:${dial.replace(/[ -]/g, '')}`} className={`${BUTTON_CLASS} mt-3 min-h-14 w-full wrap-break-word ${VARIANTS.primary}`}>
            <Phone size={20} className="shrink-0" aria-hidden />
            {name.length > 10 ? 'Phone them yourself' : `Phone ${name} yourself`}
          </a>
        )}
        {busy ? (
          // the call takes the button's place, at the button's size
          <div ref={status} tabIndex={-1} className={`enter flex items-center justify-center gap-3 rounded-[10px] bg-accent font-medium ${dial ? 'mt-2 h-12' : 'mt-3 h-14'}`}>
            <PhoneCall size={20} className="shrink-0 motion-safe:animate-pulse" aria-hidden />
            {answered ? 'Talking' : ranOut(call, answered, seconds) ? 'Checking' : 'Ringing'}
            <span role="timer" aria-label={answered ? 'Time on the call' : 'Time since we called'} className="text-xl font-semibold tabular-nums">
              {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}
            </span>
          </div>
        ) : onlyLooking ? (
          <Button className="mt-3 min-h-14 w-full" onClick={() => void api.logOut()}>
            <Phone size={20} className="shrink-0" aria-hidden />
            Sign up to call your family
          </Button>
        ) : needsNumber && !urgent ? (
          <Button className="mt-3 min-h-14 w-full" onClick={onEdit}>
            <UserRoundPen size={20} className="shrink-0" aria-hidden />
            {name.length > 10 ? 'Set up profile' : `Set up ${name}`}
          </Button>
        ) : (
          /* in an emergency, never let the AI's call pass for ringing them yourself */
          <div className={`enter flex flex-wrap gap-2 ${dial ? 'mt-2' : 'mt-3'}`}>
            <Button variant={urgent ? 'secondary' : 'primary'} className={`min-w-0 flex-1 px-3! wrap-break-word ${dial ? '' : 'min-h-14'}`} onClick={callNow} aria-label={urgent ? undefined : `Call ${name} now`}>
              <Phone size={20} className="shrink-0" aria-hidden />
              {urgent ? 'Send the AI call' : name.length > 10 ? 'Call now' : `Call ${name} now`}
            </Button>
            {!isGuest && !urgent && <StopCalls name={name} stopped={setup.stopped ?? null} onChange={onStopped} />}
          </div>
        )}
        {!(needsNumber && !urgent) && (
          <div className={`-mx-3 mt-1 flex min-h-11 flex-wrap items-center justify-between gap-x-2 ${busy && finished?.has_recording ? '' : 'empty:hidden'}`}>
            {busy ? (urgent || (isGuest && !answered)) && (
              <p className="px-3 text-[0.875rem] leading-snug text-muted text-pretty">
                {urgent && (
                  <>
                    {liveLine(name, call, answered, seconds)} {how}
                  </>
                )}
                {/* also the way in when the browser blocked the new tab; not during the call, it would reload it */}
                {isGuest && !answered && (
                  <a href={phonePage} target={PHONE_TAB} className="flex min-h-11 items-center font-medium text-ink underline underline-offset-4">
                    Open {name}'s phone
                  </a>
                )}
              </p>
            ) : (
              <>
                {heard?.has_recording && (
                  <Button variant="quiet" className="min-h-11 px-3! text-[0.875rem]" onClick={() => onHear(heard.id)}>
                    <Play size={16} aria-hidden />
                    Hear the call
                  </Button>
                )}
              </>
            )}
          </div>
        )}
      </div>
      {error && (
        <div className="mt-2">
          <Banner>{error}</Banner>
        </div>
      )}
    </section>
  )
}
