import { useCallback, useEffect, useRef, useState } from 'react'

import { openMicStream, type MicStream } from '../parent/audio/micStream'
import { isSilent, toWav } from './noteAudio'

export const MAX_SECONDS = 30

interface Session {
  context: AudioContext
  chunks: ArrayBuffer[]
  mic?: MicStream
}

/** Records up to 30 s. `onDone` gets a WAV, or null when nothing was heard. */
export function useRecorder(onDone: (wav: Blob | null) => void) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const open = useRef<Session | null>(null)
  const done = useRef(onDone)
  useEffect(() => {
    done.current = onDone
  })

  /** Let go of the microphone. Returns what was captured, if anything was open. */
  const release = useCallback(() => {
    const session = open.current
    open.current = null
    session?.mic?.close()
    void session?.context.close().catch(() => {})
    setRecording(false)
    return session?.chunks
  }, [])

  const stop = useCallback(() => {
    const chunks = release()
    if (chunks) done.current(isSilent(chunks) ? null : toWav(chunks))
  }, [release])

  /** Call straight from a tap (iOS only lets sound start there). Rejects when there is no microphone. */
  async function start() {
    release()
    const context = new AudioContext()
    void context.resume()
    const session: Session = { context, chunks: [] }
    open.current = session
    setSeconds(0)
    try {
      const mic = await openMicStream(context)
      // cancelled, or the screen was left, while the browser was asking
      if (open.current !== session) return mic.close()
      session.mic = mic
    } catch (cause) {
      if (open.current !== session) return
      release()
      throw cause
    }
    setRecording(true)
    session.mic.listen((chunk) => {
      session.chunks.push(chunk)
      // counted from the audio itself, 10 chunks a second, so the file can never run over
      if (session.chunks.length % 10 === 0) setSeconds(session.chunks.length / 10)
      if (session.chunks.length >= MAX_SECONDS * 10) stop()
    })
  }

  // leaving mid-recording releases the microphone
  useEffect(() => () => void release(), [release])

  return { recording, seconds, start, stop, cancel: release }
}
