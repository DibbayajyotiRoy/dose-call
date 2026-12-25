// Plays PCM16 chunks as they arrive, back to back on the AudioContext's clock.

const LEAD_S = 0.1 // buffered before the first chunk (and after an underrun), against crackle
const STUCK_GRACE_MS = 2000 // browsers that suspend audio never fire "ended"

export interface PcmPlayer {
  /** Schedule a chunk. Returns the performance.now() at which it will be heard. */
  push: (chunk: ArrayBuffer) => number
  /** Resolves when everything pushed so far has played (or was stopped). */
  drained: () => Promise<void>
  /** Cut the sound now and drop everything queued; `push` works again afterwards. */
  stop: () => void
}

/** A player for mono little-endian PCM16 at `sampleRate`. */
export function createPcmPlayer(context: AudioContext, sampleRate: number): PcmPlayer {
  const sources = new Set<AudioBufferSourceNode>()
  let last: AudioBufferSourceNode | null = null
  let endsAt = 0 // context time at which the scheduled audio runs out
  let spare = new Uint8Array(0) // the odd byte of a chunk that split a sample

  return {
    push: (chunk) => {
      const bytes = new Uint8Array(spare.length + chunk.byteLength)
      bytes.set(spare)
      bytes.set(new Uint8Array(chunk), spare.length)
      const count = bytes.length >> 1
      spare = bytes.slice(count * 2)

      if (context.state !== 'running') void context.resume()
      const start = endsAt > context.currentTime ? endsAt : context.currentTime + LEAD_S
      const heardAt = performance.now() + (start - context.currentTime) * 1000
      if (!count) return heardAt

      const buffer = context.createBuffer(1, count, sampleRate)
      const samples = buffer.getChannelData(0)
      const view = new DataView(bytes.buffer)
      for (let i = 0; i < count; i++) samples[i] = view.getInt16(i * 2, true) / 32768
      const source = context.createBufferSource()
      source.buffer = buffer
      source.connect(context.destination)
      source.addEventListener('ended', () => {
        source.disconnect()
        sources.delete(source)
        if (last === source) last = null
      })
      source.start(start)
      endsAt = start + buffer.duration
      sources.add(source)
      last = source
      return heardAt
    },
    drained: () =>
      new Promise((resolve) => {
        if (!last) return resolve()
        const fallback = setTimeout(resolve, (endsAt - context.currentTime) * 1000 + STUCK_GRACE_MS)
        last.addEventListener('ended', () => {
          clearTimeout(fallback)
          resolve()
        })
      }),
    stop: () => {
      sources.forEach((source) => source.stop())
      endsAt = 0
      spare = new Uint8Array(0)
    },
  }
}
