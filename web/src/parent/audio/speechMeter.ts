// Local level meter. The server decides when a turn ends; this drives the on-screen bars and
// remembers when the parent was last heard, for timing reports.

const CALIBRATION_MS = 300 // listen to the room this long before trusting the threshold
const NOISE_FACTOR = 3 // speech must be this many times louder than the room
const MIN_THRESHOLD = 0.012 // RMS (0..1) floor, so a silent room does not turn breathing into speech
const MAX_THRESHOLD = 0.08 // RMS ceiling, so talking during calibration cannot deafen the turn
const SPEECH_FRAMES = 2 // consecutive loud frames needed, so a single click is not speech
const LEVEL_FULL_SCALE = 0.15 // RMS that fills the on-screen level meter
const FRAME_MS = 50
const FRAME_SAMPLES = (16000 * FRAME_MS) / 1000

export interface SpeechMeter {
  /** Feed one PCM16 chunk; returns its level, 0..1. */
  feed: (chunk: ArrayBuffer) => number
  /** performance.now() when the parent was last heard, or 0. */
  lastLoudAt: () => number
}

/** A meter for one turn: the threshold is set from the room's noise at its start. */
export function createSpeechMeter(): SpeechMeter {
  const room: number[] = []
  let threshold = 0
  let loudFrames = 0
  let lastLoud = 0

  const hear = (rms: number, at: number) => {
    if (room.length * FRAME_MS < CALIBRATION_MS) {
      room.push(rms)
      return
    }
    if (!threshold) {
      // A low percentile, so a parent who starts talking at once does not count as room noise.
      const floor = [...room].sort((a, b) => a - b)[Math.floor(room.length / 5)]
      threshold = Math.min(MAX_THRESHOLD, Math.max(MIN_THRESHOLD, floor * NOISE_FACTOR))
      console.info(`mic noise floor ${floor.toFixed(4)}, speech threshold ${threshold.toFixed(4)}`)
    }
    loudFrames = rms > threshold ? loudFrames + 1 : 0
    if (loudFrames >= SPEECH_FRAMES) lastLoud = at
  }

  return {
    feed: (chunk) => {
      const samples = new Int16Array(chunk)
      const now = performance.now()
      let peak = 0
      for (let start = 0; start < samples.length; start += FRAME_SAMPLES) {
        const frame = samples.subarray(start, start + FRAME_SAMPLES)
        const rms = Math.sqrt(frame.reduce((sum, v) => sum + v * v, 0) / frame.length) / 32768
        const after = Math.max(0, samples.length - start - frame.length)
        hear(rms, now - (after / FRAME_SAMPLES) * FRAME_MS)
        peak = Math.max(peak, rms)
      }
      return Math.min(1, peak / LEVEL_FULL_SCALE)
    },
    lastLoudAt: () => lastLoud,
  }
}
