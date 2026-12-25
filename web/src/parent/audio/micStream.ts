// The microphone as a stream of 16 kHz mono PCM16 chunks of about 100 ms.

export type ChunkHandler = (chunk: ArrayBuffer) => void

export interface MicStream {
  /** Deliver chunks captured from now on to `handler`; null stops delivery. */
  listen: (handler: ChunkHandler | null) => void
  setMuted: (muted: boolean) => void
  /** False once the phone has taken the microphone away. */
  isLive: () => boolean
  close: () => void
}

/** Ask for the microphone and start capturing. Needs a secure context (`context.audioWorklet`). */
export async function openMicStream(context: AudioContext): Promise<MicStream> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  })
  const [track] = stream.getAudioTracks()
  try {
    await context.audioWorklet.addModule(new URL('./pcm-worklet.js?no-inline', import.meta.url))
  } catch (cause) {
    track.stop()
    throw cause
  }
  const source = context.createMediaStreamSource(stream)
  const worklet = new AudioWorkletNode(context, 'pcm-capture')
  source.connect(worklet).connect(context.destination) // it outputs silence; connected so that it runs

  let deliver: ChunkHandler | null = null
  worklet.port.onmessage = ({ data }: MessageEvent<ArrayBuffer>) => {
    if (track.enabled) deliver?.(data)
  }

  return {
    listen: (handler) => {
      deliver = handler
      if (handler) worklet.port.postMessage('reset') // drop audio from before the parent's turn
    },
    setMuted: (muted) => {
      track.enabled = !muted
    },
    isLive: () => track.readyState === 'live',
    close: () => {
      deliver = null
      source.disconnect()
      worklet.disconnect()
      track.stop()
    },
  }
}
