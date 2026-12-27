/** A recorded note as a 16 kHz mono 16-bit WAV, from the chunks micStream delivers. */
export function toWav(chunks: ArrayBuffer[], rate = 16000): Blob {
  const size = chunks.reduce((sum, chunk) => sum + chunk.byteLength, 0)
  const header = new DataView(new ArrayBuffer(44))
  const text = (at: number, value: string) => [...value].forEach((c, i) => header.setUint8(at + i, c.charCodeAt(0)))
  text(0, 'RIFF')
  header.setUint32(4, 36 + size, true)
  text(8, 'WAVE')
  text(12, 'fmt ')
  header.setUint32(16, 16, true) // fmt length
  header.setUint16(20, 1, true) // PCM
  header.setUint16(22, 1, true) // mono
  header.setUint32(24, rate, true)
  header.setUint32(28, rate * 2, true) // bytes a second
  header.setUint16(32, 2, true) // bytes a sample
  header.setUint16(34, 16, true) // bits
  text(36, 'data')
  header.setUint32(40, size, true)
  return new Blob([header.buffer, ...chunks], { type: 'audio/wav' })
}

/** Nothing louder than room hiss. */
export const isSilent = (chunks: ArrayBuffer[]) => !chunks.some((chunk) => new Int16Array(chunk).some((v) => Math.abs(v) > 800))
