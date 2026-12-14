// A mono 32-bit float WAV, so the recording plays back exactly as the worklet produced
// it (ADR-0040).

const HEADER_BYTES = 44
const BYTES_PER_SAMPLE = 4
const IEEE_FLOAT = 3

/** Encodes mono samples as a 32-bit float WAV file. */
export function encodeWav(samples: Float32Array, sampleRateHz: number): ArrayBuffer {
  const dataBytes = samples.length * BYTES_PER_SAMPLE
  const buffer = new ArrayBuffer(HEADER_BYTES + dataBytes)
  const view = new DataView(buffer)
  const ascii = (offset: number, text: string) => {
    for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i))
  }

  ascii(0, 'RIFF')
  view.setUint32(4, HEADER_BYTES - 8 + dataBytes, true)
  ascii(8, 'WAVE')
  ascii(12, 'fmt ')
  view.setUint32(16, 16, true) // fmt chunk size
  view.setUint16(20, IEEE_FLOAT, true)
  view.setUint16(22, 1, true) // channels
  view.setUint32(24, sampleRateHz, true)
  view.setUint32(28, sampleRateHz * BYTES_PER_SAMPLE, true) // bytes per second
  view.setUint16(32, BYTES_PER_SAMPLE, true) // bytes per frame
  view.setUint16(34, 8 * BYTES_PER_SAMPLE, true) // bits per sample
  ascii(36, 'data')
  view.setUint32(40, dataBytes, true)
  for (let i = 0; i < samples.length; i++) {
    view.setFloat32(HEADER_BYTES + i * BYTES_PER_SAMPLE, samples[i], true)
  }
  return buffer
}
