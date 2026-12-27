// Ringtone made with oscillators (no audio files), plus vibration.

const RING_EVERY_MS = 3000
const NOTE_S = 0.4
const VOLUME = 0.25

/** Ring and vibrate until the returned function is called. */
export function startRinging(context: AudioContext): () => void {
  const master = context.createGain()
  master.connect(context.destination)

  const tone = (frequency: number, at: number) => {
    const oscillator = context.createOscillator()
    const envelope = context.createGain()
    oscillator.frequency.value = frequency
    envelope.gain.setValueAtTime(0, at)
    envelope.gain.linearRampToValueAtTime(VOLUME, at + 0.03)
    envelope.gain.setValueAtTime(VOLUME, at + NOTE_S - 0.05)
    envelope.gain.linearRampToValueAtTime(0, at + NOTE_S)
    oscillator.connect(envelope).connect(master)
    oscillator.start(at)
    oscillator.stop(at + NOTE_S)
  }
  const burst = () => {
    void context.resume()
    navigator.vibrate?.([400, 200, 400])
    // with no tap yet there is no sound, and tones queued now would all play at once later
    if (context.state === 'suspended') return
    for (const delay of [0, 0.6]) {
      tone(440, context.currentTime + delay)
      tone(554, context.currentTime + delay)
    }
  }

  burst()
  const timer = setInterval(burst, RING_EVERY_MS)
  return () => {
    clearInterval(timer)
    master.disconnect()
    navigator.vibrate?.(0)
  }
}
