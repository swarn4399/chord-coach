import { describe, expect, it } from 'vitest'
import { mixToMono, Resampler, TARGET_SAMPLE_RATE_HZ } from './resample'

const sine = (frequencyHz: number, rateHz: number, seconds: number): Float32Array =>
  Float32Array.from({ length: Math.round(rateHz * seconds) }, (_, i) =>
    Math.sin((2 * Math.PI * frequencyHz * i) / rateHz),
  )

const resampleWhole = (input: Float32Array, rateHz: number): Float32Array => {
  const resampler = new Resampler(rateHz)
  const output = new Float32Array(resampler.maxOutputLength(input.length))
  return output.subarray(0, resampler.process(input, output))
}

/** Drops the first and last 10% so the kernel's warm-up and tail don't count. */
const middle = (samples: Float32Array): Float32Array =>
  samples.subarray(Math.floor(samples.length * 0.1), Math.floor(samples.length * 0.9))

/** Frequency from upward zero crossings, each located by linear interpolation. */
const frequencyOf = (samples: Float32Array, rateHz: number): number => {
  const crossings: number[] = []
  for (let i = 1; i < samples.length; i++) {
    if (samples[i - 1] < 0 && samples[i] >= 0) {
      crossings.push(i - 1 + samples[i - 1] / (samples[i - 1] - samples[i]))
    }
  }
  const cycles = crossings.length - 1
  return (cycles * rateHz) / (crossings[cycles] - crossings[0])
}

const rms = (samples: Float32Array): number =>
  Math.sqrt(samples.reduce((sum, x) => sum + x * x, 0) / samples.length)

describe('Resampler', () => {
  it.each([
    [440, 48000],
    [440, 44100],
    [8000, 48000],
    [8000, 44100],
  ])('keeps a %s Hz sine at %s Hz input at its frequency', (frequencyHz, rateHz) => {
    const output = resampleWhole(sine(frequencyHz, rateHz, 1), rateHz)
    expect(Math.abs(frequencyOf(middle(output), TARGET_SAMPLE_RATE_HZ) - frequencyHz)).toBeLessThan(1)
  })

  it('attenuates a 15 kHz tone, above the output Nyquist, at least 40 dB below a 440 Hz one', () => {
    const passband = rms(middle(resampleWhole(sine(440, 48000, 1), 48000)))
    const aliased = rms(middle(resampleWhole(sine(15000, 48000, 1), 48000)))
    expect(passband).toBeCloseTo(Math.SQRT1_2, 2)
    expect(aliased / passband).toBeLessThan(0.01)
  })

  it('gives exactly the same output fed in 128-sample blocks as fed whole', () => {
    const input = sine(440, 48000, 0.5)
    const resampler = new Resampler(48000)
    const output = new Float32Array(resampler.maxOutputLength(input.length))
    const block = new Float32Array(resampler.maxOutputLength(128))
    let written = 0
    for (let start = 0; start < input.length; start += 128) {
      const count = resampler.process(input.subarray(start, start + 128), block)
      output.set(block.subarray(0, count), written)
      written += count
    }
    expect(output.subarray(0, written)).toEqual(resampleWhole(input, 48000))
  })

  it('refuses an output buffer that is too short', () => {
    const resampler = new Resampler(48000)
    expect(() => resampler.process(new Float32Array(4800), new Float32Array(10))).toThrow(RangeError)
  })
})

describe('mixToMono', () => {
  it('averages the channels', () => {
    const out = new Float32Array(2)
    const frames = mixToMono([Float32Array.of(1, 0.5), Float32Array.of(0, -0.5)], out)
    expect(frames).toBe(2)
    expect(Array.from(out)).toEqual([0.5, 0])
  })

  it('writes nothing for an input with no channels', () => {
    expect(mixToMono([], new Float32Array(4))).toBe(0)
  })
})
