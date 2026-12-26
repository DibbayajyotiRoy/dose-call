import { Phone, PhoneCall } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useState } from 'react'

import { api, type Call, type Setup } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Card from '../ui/Card'
import { clock } from '../ui/format'

interface Props {
  setup: Setup
  phoneCalls: boolean | null
  justSetUp: boolean
  now: Date
  calls: Call[]
  onCalled: () => Promise<void>
}

/** When the next scheduled call comes, and where it will ring. "" with no daily times. */
function nextCall(setup: Setup, phoneCalls: boolean | null, now: Date) {
  const times = [...new Set(setup.medicines.flatMap((medicine) => medicine.times))].sort()
  const later = times.find((time) => time > now.toTimeString().slice(0, 5))
  const time = later ?? times[0]
  if (!time) return ''
  const when = `${later ? 'today' : 'tomorrow'} at ${clock(time)}`
  if (!setup.phone || phoneCalls === false) return `${when}, on the parent's phone page`
  // the server only rings real phones in these hours; outside them it rings the page
  if (time < '07:00' || time > '22:30') return `${when}, on the parent's phone page (too late or early to ring a phone)`
  return `${when}, to ${setup.phone.replaceAll(' ', '\u00a0')}` // the number stays on one line
}

/** The one big action: ring the parent now, and show that it is ringing. */
export default function CallNowCard({ setup, phoneCalls, justSetUp, now, calls, onCalled }: Props) {
  const name = setup.parent_name
  const phoneRings = setup.phone !== '' && phoneCalls !== false
  const next = nextCall(setup, phoneCalls, now)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const reduced = useReducedMotion()
  const [left, setLeft] = useState<number | null>(null)

  // asked again after each try and each new call, scheduled ones included
  useEffect(() => {
    if (phoneRings && !starting) api.me().then((me) => setLeft(me.phone_calls_left_today), () => {})
  }, [phoneRings, starting, calls.length])
  const live = calls.find((call) => call.status === 'ringing' || call.status === 'active')

  async function callNow() {
    setStarting(true)
    setError('')
    try {
      await api.callNow()
      await onCalled()
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setStarting(false)
    }
  }

  const label = live ? (live.status === 'ringing' ? `Ringing ${name}…` : `${name} is on the call`) : starting ? 'Starting the call…' : `Call ${name} now`

  return (
    <Card className="space-y-4 text-center">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-balance">{justSetUp ? 'All set' : `How is ${name} doing today?`}</h1>
        <p className="mt-1 text-muted text-pretty">
          {live
            ? `Keep this page open. ${name}'s answer will show up here.`
            : next
              ? `${justSetUp ? 'First' : 'Next'} call: ${next}.`
              : 'No daily dose times yet. You can call right now.'}
        </p>
      </div>
      <Button className="w-full min-h-16 rounded-full text-lg" onClick={callNow} disabled={starting || Boolean(live)}>
        {live ? (
          <motion.span animate={reduced ? undefined : { rotate: [0, -14, 14, -10, 10, 0] }} transition={{ repeat: Infinity, duration: 1.2, repeatDelay: 0.4 }}>
            <PhoneCall size={22} aria-hidden />
          </motion.span>
        ) : (
          <Phone size={22} aria-hidden />
        )}
        <span aria-live="polite">{label}</span>
      </Button>
      {phoneRings && left !== null && (
        <p className="text-sm text-muted tabular-nums">
          {left} phone {left === 1 ? 'call' : 'calls'} left today
        </p>
      )}
      {error && <Banner>{error}</Banner>}
    </Card>
  )
}
