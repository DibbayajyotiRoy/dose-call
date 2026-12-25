// Audio thread: microphone samples at the context's rate -> 100 ms chunks of 16 kHz PCM16.

const TARGET_RATE = 16000
const CHUNK_SAMPLES = TARGET_RATE / 10

class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.ratio = sampleRate / TARGET_RATE // input samples per output sample, may be fractional
    this.reset()
    this.port.onmessage = () => this.reset()
  }

  reset() {
    this.chunk = new Int16Array(CHUNK_SAMPLES)
    this.filled = 0
    this.sum = 0
    this.need = this.ratio
  }

  // Each output sample is the average of the `ratio` input samples it covers, split at the edges:
  // a box low-pass and decimation in one step.
  add(sample) {
    let left = 1
    while (left >= this.need) {
      this.emit((this.sum + sample * this.need) / this.ratio)
      left -= this.need
      this.sum = 0
      this.need = this.ratio
    }
    this.sum += sample * left
    this.need -= left
  }

  emit(value) {
    this.chunk[this.filled++] = Math.max(-1, Math.min(1, value)) * 32767
    if (this.filled < CHUNK_SAMPLES) return
    this.port.postMessage(this.chunk.buffer, [this.chunk.buffer])
    this.chunk = new Int16Array(CHUNK_SAMPLES)
    this.filled = 0
  }

  process(inputs) {
    const channel = inputs[0][0]
    if (channel) for (const sample of channel) this.add(sample)
    return true
  }
}

registerProcessor('pcm-capture', PcmCapture)
