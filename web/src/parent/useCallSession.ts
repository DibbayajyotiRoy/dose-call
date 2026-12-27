// The parent's phone as a state machine. Screens only render what this returns and call its actions.

import { MicOff } from 'lucide-react'
import { useMotionValue, type MotionValue } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'

import { api, ApiError, isGuest, type IncomingCall } from '../api'
import { openMicStream, type MicStream } from './audio/micStream'
import { startRinging } from './audio/ringtone'
import type { ShownError } from './components/ErrorLine'
import { labelsFor, PROBLEM_ICONS, type Labels, type Problem, type SetupProblem } from './labels'
import { startLiveCall, type LiveCall } from './live/liveCall'
import type { LiveTimings } from './live/protocol'

export type CallState = 'setup' | 'waiting' | 'ringing' | 'speaking' | 'listening' | 'thinking' | 'ended'

const TRANSITIONS: Record<CallState, CallState[]> = {
  setup: ['waiting'],
  waiting: ['ringing'],
  ringing: ['waiting', 'thinking'],
  thinking: ['speaking', 'listening', 'waiting', 'ended'],
  speaking: ['listening', 'thinking', 'ended'],
  listening: ['speaking', 'thinking', 'ended'],
  ended: ['waiting'],
}

const POLL_MS = 2000
const POLL_TIMEOUT_MS = 5000
const REPLY_TIMEOUT_MS = 45_000 // longest wait to connect or for the agent's reply
const ENDED_MS = 3500

export interface Line {
  speaker: 'agent' | 'parent'
  text: string
  /** Still being spoken: a live subtitle that will change. */
  pending: boolean
}

export interface CallSession {
  state: CallState
  call: IncomingCall | null
  /** Who this phone belongs to, "" until known. */
  name: string
  /** The last thing said on each side, oldest first. */
  lines: Line[]
  /** The server's timings for the last agent line; for debugging, not shown to the parent. */
  timings: LiveTimings | null
  /** The last failure, in the parent's words. */
  error: ShownError | null
  /** The screen's words, in the parent's language from the saved setup, then from each call. */
  labels: Labels
  muted: boolean
  /** performance.now() when the call was answered. */
  startedAt: number
  durationMs: number
  /** Live microphone level, 0..1. */
  level: MotionValue<number>
  turnOn: () => void
  answer: () => void
  decline: () => void
  hangUp: () => void
  toggleMute: () => void
  doneSpeaking: () => void
}

/** api.ts has no timeout, and a hung request must not freeze the phone. */
function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new ApiError(0, 'timeout')), ms)
    promise.then(resolve, reject).finally(() => clearTimeout(timer))
  })
}

/** A failed request, never shown in the server's words. */
const problemOf = (error: unknown): Problem =>
  error instanceof ApiError && error.status === 0 ? 'connection' : 'unavailable'

const keepAwake = () =>
  void navigator.wakeLock?.request('screen').catch((error) => console.info('wake lock refused:', error.name))

/** Drives the whole parent side: standby, ringing, the conversation and hanging up. */
export function useCallSession(): CallSession {
  // A sample's visitor has no "Turn on calls" to tap: tapping Answer allows sound and microphone.
  const first: CallState = isGuest ? 'waiting' : 'setup'
  const [state, setState] = useState<CallState>(first)
  const [savedName, setSavedName] = useState('')
  const [call, setCall] = useState<IncomingCall | null>(null)
  const [lines, setLines] = useState<Line[]>([])
  const [timings, setTimings] = useState<LiveTimings | null>(null)
  const [problem, setProblem] = useState<Problem | null>(null)
  const [setupError, setSetupError] = useState<SetupProblem | null>(null)
  const [lang, setLang] = useState('')
  const [muted, setMuted] = useState(false)
  const [startedAt, setStartedAt] = useState(0)
  const [durationMs, setDurationMs] = useState(0)
  const level = useMotionValue(0)

  const stateRef = useRef<CallState>(first)
  const pollNow = useRef(isGuest) // their call is usually already ringing when the tab opens
  const contextRef = useRef<AudioContext | null>(null)
  const micRef = useRef<MicStream | null>(null)
  const liveRef = useRef<LiveCall | null>(null)
  const handledRef = useRef(new Set<number>())
  const mutedRef = useRef(false)
  const startedRef = useRef(0)
  const turningOnRef = useRef(false)

  const go = useCallback((next: CallState) => {
    const from = stateRef.current
    if (from === next) return
    if (!TRANSITIONS[from].includes(next)) return console.warn(`state ${from} -> ${next} refused`)
    console.info(`state ${from} -> ${next}`)
    stateRef.current = next
    setState(next)
  }, [])

  const applyMute = useCallback((value: boolean) => {
    mutedRef.current = value
    setMuted(value)
    micRef.current?.setMuted(value)
    liveRef.current?.setMuted(value)
  }, [])

  const turnOn = useCallback(async () => {
    if (turningOnRef.current || stateRef.current !== 'setup') return
    contextRef.current ??= new AudioContext() // created inside the tap, so sound is allowed later
    void contextRef.current.resume()
    if (!navigator.mediaDevices || !contextRef.current.audioWorklet) {
      return setSetupError('needsHttps')
    }
    turningOnRef.current = true
    try {
      micRef.current = await openMicStream(contextRef.current)
      setSetupError(null)
      keepAwake()
      go('waiting')
    } catch (cause) {
      console.warn('microphone unavailable:', cause)
      setSetupError(cause instanceof DOMException && cause.name === 'NotAllowedError' ? 'micBlocked' : 'noMic')
    } finally {
      turningOnRef.current = false
    }
  }, [go])

  /** Open the live connection for the ringing call. Until it is ready, a failure rings again. */
  const answer = useCallback(async () => {
    if (stateRef.current !== 'ringing' || !call) return
    const context = (contextRef.current ??= new AudioContext()) // a sample's first tap
    void context.resume()
    setLines([])
    setTimings(null)
    setProblem(null)
    applyMute(false)
    go('thinking')
    try {
      // The phone may have taken the microphone away since setup (another call, screen lock).
      if (!micRef.current?.isLive()) {
        micRef.current?.close()
        micRef.current = await openMicStream(context)
      }
    } catch (cause) {
      console.warn('microphone unavailable:', cause)
      // a sample's visitor never saw the setup screen, so say how to allow it here
      if (isGuest) setSetupError(cause instanceof DOMException && cause.name === 'NotAllowedError' ? 'micBlocked' : 'noMic')
      else setProblem('mic')
      return go('waiting')
    }

    setSetupError(null)
    let ready = false
    startedRef.current = performance.now()
    setStartedAt(startedRef.current)
    liveRef.current = startLiveCall(call.id, context, micRef.current, {
      onReady: () => {
        ready = true
        handledRef.current.add(call.id)
      },
      onState: go,
      // One line per side: newer words replace older ones, and silence shows nothing.
      onLine: (speaker, text, pending) =>
        setLines((all) => {
          const others = all.filter((line) => line.speaker !== speaker)
          return text.trim() ? [...others, { speaker, text, pending }] : others
        }),
      onTimings: setTimings,
      onLevel: (value) => level.set(value),
      onOver: (failure) => {
        liveRef.current = null
        setProblem(failure)
        if (!ready && !handledRef.current.has(call.id)) return go('waiting')
        setDurationMs(performance.now() - startedRef.current)
        go('ended')
      },
    })
  }, [applyMute, call, go, level])

  const decline = useCallback(() => {
    if (stateRef.current !== 'ringing' || !call) return
    handledRef.current.add(call.id)
    setProblem(null)
    go('waiting')
    void api.decline(call.id).catch((cause) => setProblem(problemOf(cause)))
  }, [call, go])

  const hangUp = useCallback(() => {
    if (!liveRef.current || !call) return
    handledRef.current.add(call.id) // even if not connected yet: the parent ended it
    liveRef.current.hangUp()
  }, [call])

  // A server that never connects or never replies must not freeze the phone.
  useEffect(() => {
    if (state !== 'thinking') return
    const timer = setTimeout(() => liveRef.current?.fail('unavailable'), REPLY_TIMEOUT_MS)
    return () => clearTimeout(timer)
  }, [state])

  // Before any call, speak the saved language. A call's own language wins, even if it arrived first.
  useEffect(() => {
    api
      .getSetup()
      .then((setup) => {
        setLang((current) => current || setup.lang)
        setSavedName(setup.parent_name)
      })
      .catch((cause) => console.info('setup language unknown:', cause.message))
  }, [])

  // Ring while there is a call to answer.
  const ringing = state === 'ringing'
  useEffect(() => (ringing ? startRinging((contextRef.current ??= new AudioContext())) : undefined), [ringing])

  // Poll in standby and while ringing, so a cancelled or timed-out call stops ringing.
  const polling = state === 'waiting' || state === 'ringing'
  useEffect(() => {
    if (!polling) return
    let stopped = false
    let timer = 0
    const poll = async () => {
      try {
        const { call: incoming } = await withTimeout(api.incoming(), POLL_TIMEOUT_MS)
        if (stopped) return
        const next = incoming && !handledRef.current.has(incoming.id) ? incoming : null
        setCall(next)
        if (next) {
          setLang(next.lang)
          go('ringing')
        } else {
          go('waiting')
          setProblem(null)
        }
      } catch (cause) {
        if (stopped) return
        setProblem(problemOf(cause))
        go('waiting')
      }
      if (!stopped) timer = window.setTimeout(poll, POLL_MS)
    }
    // A failed Answer should show its message for a moment before the same call rings again.
    timer = window.setTimeout(poll, pollNow.current ? 0 : POLL_MS)
    pollNow.current = false
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [polling, go])

  useEffect(() => {
    if (state !== 'ended' || isGuest) return // a sample stays: the answer is in the first tab
    const timer = setTimeout(() => {
      setProblem(null)
      go('waiting')
    }, ENDED_MS)
    return () => clearTimeout(timer)
  }, [state, go])

  // The browser drops the wake lock whenever the page is hidden.
  useEffect(() => {
    const onVisible = () => {
      if (!document.hidden && stateRef.current !== 'setup') keepAwake()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      document.removeEventListener('visibilitychange', onVisible)
      liveRef.current?.dispose()
      micRef.current?.close()
    }
  }, [])

  const labels = labelsFor(lang)
  let error: ShownError | null = null
  if (setupError) error = { Icon: MicOff, text: labels[setupError] }
  else if (problem) error = { Icon: PROBLEM_ICONS[problem], text: labels.problems[problem] }

  return {
    state,
    call,
    name: call?.parent_name ?? savedName,
    lines,
    timings,
    error,
    labels,
    muted,
    startedAt,
    durationMs,
    level,
    turnOn: () => void turnOn(),
    answer: () => void answer(),
    decline,
    hangUp,
    toggleMute: () => applyMute(!mutedRef.current),
    doneSpeaking: () => liveRef.current?.doneSpeaking(),
  }
}
