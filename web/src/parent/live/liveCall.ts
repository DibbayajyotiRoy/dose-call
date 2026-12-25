// One answered call: the socket, the agent's voice, the parent's microphone and the timing reports.

import { api } from '../../api'
import type { Problem } from '../labels'
import type { MicStream } from '../audio/micStream'
import { createPcmPlayer, type PcmPlayer } from '../audio/pcmPlayer'
import { createSpeechMeter, type SpeechMeter } from '../audio/speechMeter'
import type { LiveTimings, ServerMessage } from './protocol'
import { openCallSocket } from './socket'

export interface LiveCallEvents {
  /** The server accepted the call. */
  onReady: () => void
  onState: (state: 'speaking' | 'listening' | 'thinking') => void
  onLine: (speaker: 'agent' | 'parent', text: string, pending: boolean) => void
  onTimings: (timings: LiveTimings) => void
  onLevel: (level: number) => void
  /** Called once, with what went wrong if anything did. */
  onOver: (problem: Problem | null) => void
}

export interface LiveCall {
  setMuted: (muted: boolean) => void
  doneSpeaking: () => void
  hangUp: () => void
  /** Give up on a call that has stopped working. */
  fail: (problem: Problem) => void
  /** Release everything without reporting. */
  dispose: () => void
}

/** The parent's turn being measured, from `listening` until the agent is heard again. */
interface Turn {
  number: number
  startedAt: number
  meter: SpeechMeter
  speechDetected: boolean
  bytes: number
  recordMs: number
  /** performance.now() when the latest `parent` arrived; 0 while they are still speaking. */
  heardAt: number
}

/** Connect an answered call and run it until it is over. */
export function startLiveCall(callId: number, context: AudioContext, mic: MicStream, events: LiveCallEvents): LiveCall {
  let player: PcmPlayer | null = null // exists once the server is ready
  let turn: Turn | null = null
  let muted = false
  let bargeIn = false // the microphone stays on while the agent speaks, so the parent can cut in
  let hearing: Turn | null = null // the turn being measured; null while the agent has the floor
  let interrupted = -1 // the last agent line the parent talked over
  let dropAudio = false // until the next agent line, any audio still arriving is the interrupted one's
  let ending = false // the server has said goodbye, so its closing the socket is expected
  let over = false

  /** Send what was measured for the finished turn; `audioAt` is when the reply is heard. */
  const report = (audioAt = performance.now()) => {
    if (!turn?.heardAt) return
    const { number, meter, speechDetected, bytes, recordMs, heardAt } = turn
    turn = null
    void api
      .reportTiming(callId, {
        turn: number,
        record_ms: recordMs,
        speech_detected: speechDetected,
        audio_bytes: bytes,
        round_trip_ms: Math.round(performance.now() - heardAt),
        silence_to_audio_ms: Math.max(0, Math.round(audioAt - (meter.lastLoudAt() || heardAt))),
      })
      .catch((cause) => console.info('timing not sent:', cause.message))
  }

  const sendMic = (chunk: ArrayBuffer) => {
    if (hearing) {
      hearing.bytes += chunk.byteLength
      events.onLevel(hearing.meter.feed(chunk))
    }
    socket.sendAudio(chunk)
  }

  const stopMeasuring = () => {
    hearing = null
    events.onLevel(0)
  }

  const stopMic = () => {
    mic.listen(null)
    stopMeasuring()
  }

  const dispose = () => {
    over = true
    stopMic()
    player?.stop()
    socket.close()
  }

  const finish = (problem: Problem | null = null) => {
    if (over) return
    report()
    dispose()
    events.onOver(problem)
  }

  const listen = (number: number) => {
    turn = hearing = {
      number,
      startedAt: performance.now(),
      meter: createSpeechMeter(),
      speechDetected: false,
      bytes: 0,
      recordMs: 0,
      heardAt: 0,
    }
    events.onState('listening')
    if (!bargeIn) mic.listen(sendMic) // with barge-in it has been on since `ready`
  }

  const onMessage = (message: ServerMessage) => {
    console.info('live recv', JSON.stringify(message))
    switch (message.type) {
      case 'ready':
        player = createPcmPlayer(context, message.audio.sample_rate)
        bargeIn = message.barge_in
        if (bargeIn) mic.listen(sendMic)
        return events.onReady()
      case 'agent':
        dropAudio = false
        if (bargeIn) stopMeasuring()
        else stopMic()
        events.onState('speaking')
        return events.onLine('agent', message.text, false)
      case 'audio_end':
        events.onTimings(message.timings)
        return void player?.drained().then(() => {
          // Stopping the player also resolves this, so check for an interrupt only now.
          if (!over && message.turn !== interrupted) socket.send({ type: 'playback_done', turn: message.turn })
        })
      case 'interrupt':
        interrupted = message.turn
        dropAudio = true
        player?.stop()
        return events.onState('listening')
      case 'listening':
        return listen(message.turn)
      case 'speech_start':
        // Also sent when the parent goes on after a short pause, undoing `parent` and `thinking`.
        if (!turn) return
        turn.speechDetected = true
        turn.heardAt = 0
        return events.onState('listening')
      case 'partial':
        return events.onLine('parent', message.text, true)
      case 'parent':
        // The turn is measured until the next `agent`: a short pause is not the end.
        if (turn) {
          turn.heardAt = performance.now()
          turn.recordMs = Math.round(turn.heardAt - turn.startedAt)
        }
        return events.onLine('parent', message.text, false)
      case 'thinking':
        return events.onState('thinking')
      case 'ended':
        ending = true
        stopMic()
        return void (player?.drained() ?? Promise.resolve()).then(() => finish())
      case 'error':
        return finish(message.code ?? 'unavailable')
    }
  }

  const socket = openCallSocket(callId, {
    onOpen: () => {
      socket.send({ type: 'start' })
      if (muted) socket.send({ type: 'mute', on: true })
    },
    onMessage,
    onAudio: (chunk) => {
      if (!player || dropAudio) return
      const heardAt = player.push(chunk)
      report(heardAt)
    },
    onClose: () => {
      if (ending) return
      finish('connection')
    },
  })

  return {
    setMuted: (value) => {
      muted = value
      mic.setMuted(value)
      if (value) events.onLevel(0)
      socket.send({ type: 'mute', on: value })
    },
    doneSpeaking: () => socket.send({ type: 'done_speaking' }),
    hangUp: () => {
      if (socket.isOpen()) socket.send({ type: 'hangup' })
      else void api.hangUp(callId).catch((cause) => console.info('hangup:', cause.message))
      finish()
    },
    fail: finish,
    dispose,
  }
}
