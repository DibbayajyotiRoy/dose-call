import { Phone, PhoneCall } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'

import { api, type Call } from '../api'
import Banner from '../ui/Banner'
import Button from '../ui/Button'
import Card from '../ui/Card'

interface Props {
  name: string
  calls: Call[]
  onCalled: () => Promise<void>
}

/** The one big action: ring the parent now, and show that it is ringing. */
export default function CallNowCard({ name, calls, onCalled }: Props) {
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const reduced = useReducedMotion()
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
        <h1 className="text-2xl font-bold tracking-tight text-balance">How is {name} doing today?</h1>
        <p className="mt-1 text-muted text-pretty">
          {live ? `Keep this page open. ${name}'s answer will show up here.` : `We call at each dose time. You can also call right now.`}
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
      {error && <Banner>{error}</Banner>}
    </Card>
  )
}
