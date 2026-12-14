import { describe, expect, it } from 'vitest'
import { encodeWav } from './wav'

const ascii = (view: DataView, offset: number, length: number) =>
  String.fromCharCode(...Array.from({ length }, (_, i) => view.getUint8(offset + i)))

describe('encodeWav', () => {
  const samples = Float32Array.of(0, 0.5, -1, 0.25)
  const view = new DataView(encodeWav(samples, 22050))

  it('writes a mono 32-bit float WAV header', () => {
    expect(view.byteLength).toBe(44 + 4 * samples.length)
    expect(ascii(view, 0, 4)).toBe('RIFF')
    expect(view.getUint32(4, true)).toBe(view.byteLength - 8)
    expect(ascii(view, 8, 8)).toBe('WAVEfmt ')
    expect(view.getUint32(16, true)).toBe(16)
    expect(view.getUint16(20, true)).toBe(3) // IEEE float
    expect(view.getUint16(22, true)).toBe(1)
    expect(view.getUint32(24, true)).toBe(22050)
    expect(view.getUint32(28, true)).toBe(22050 * 4)
    expect(view.getUint16(32, true)).toBe(4)
    expect(view.getUint16(34, true)).toBe(32)
    expect(ascii(view, 36, 4)).toBe('data')
    expect(view.getUint32(40, true)).toBe(4 * samples.length)
  })

  it('stores the samples exactly', () => {
    const stored = Array.from(samples, (_, i) => view.getFloat32(44 + 4 * i, true))
    expect(stored).toEqual(Array.from(samples))
  })
})
