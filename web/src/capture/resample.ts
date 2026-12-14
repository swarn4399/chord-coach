// Streaming mic downsampler: mono mixdown + windowed-sinc resampling to 22.05 kHz
// (ADR-0003, ADR-0039). Nothing here allocates once constructed, so it can run on the
// AudioWorklet's audio thread without garbage-collection pauses.

/** The rate the engine analyses at (BTC and beat tracking both expect it). */
export const TARGET_SAMPLE_RATE_HZ = 22050

/** Low-pass cutoff as a fraction of the output rate (Nyquist is 0.5). */
const CUTOFF_FRACTION = 0.45
/** Kernel half-width, in output samples. Wider is a sharper low-pass but more work. */
const HALF_WIDTH_OUTPUT_SAMPLES = 24
/** Kernel table points per input sample; lookups interpolate linearly between them. */
const TABLE_POINTS_PER_SAMPLE = 256
/** Input samples taken per pass through the internal buffer. */
const CHUNK_SAMPLES = 256

/**
 * Averages the channels into `out` and returns the number of frames written (0 for no
 * channels, as an AudioWorklet input with nothing connected has).
 */
export function mixToMono(channels: readonly Float32Array[], out: Float32Array): number {
  if (channels.length === 0) return 0
  const frames = channels[0].length
  for (let i = 0; i < frames; i++) {
    let sum = 0
    for (const channel of channels) sum += channel[i]
    out[i] = sum / channels.length
  }
  return frames
}

/**
 * Converts a mono stream from an integer `inputRateHz` (at least 22.05 kHz) down to
 * TARGET_SAMPLE_RATE_HZ, keeping state between calls, so feeding a signal in blocks gives
 * exactly the same output as feeding it whole. Output lags input by the kernel's
 * half-width (about 1 ms); the last half-width of input stays buffered.
 */
export class Resampler {
  private readonly inputRateHz: number
  private readonly outputRateHz = TARGET_SAMPLE_RATE_HZ
  /** Kernel half-width in input samples × outputRateHz (an integer, like `position`). */
  private readonly halfWidth: number
  private readonly kernel: Float32Array
  private readonly buffer: Float32Array
  private length: number
  /** Position of the next output in the buffer, in input samples × outputRateHz. */
  private position: number

  constructor(inputRateHz: number) {
    const outputRateHz = this.outputRateHz
    this.inputRateHz = inputRateHz
    this.halfWidth = HALF_WIDTH_OUTPUT_SAMPLES * inputRateHz
    const halfWidthSamples = this.halfWidth / outputRateHz
    this.kernel = buildKernel(halfWidthSamples, (CUTOFF_FRACTION * outputRateHz) / inputRateHz)
    const context = Math.ceil(halfWidthSamples)
    this.buffer = new Float32Array(2 * context + 2 + CHUNK_SAMPLES)
    // Zeros before the first sample, so the first output is centred on input sample 0.
    this.length = context
    this.position = context * outputRateHz
  }

  /** The most samples one `process` call can write for an input of this length. */
  maxOutputLength(inputLength: number): number {
    return Math.ceil((inputLength * this.outputRateHz) / this.inputRateHz) + 1
  }

  /** Resamples `input` into `output` and returns how many samples were written. */
  process(input: Float32Array, output: Float32Array): number {
    let read = 0
    let written = 0
    while (read < input.length) {
      const take = Math.min(this.buffer.length - this.length, input.length - read)
      for (let i = 0; i < take; i++) this.buffer[this.length + i] = input[read + i]
      this.length += take
      read += take
      written = this.emitReady(output, written)
      this.discardConsumed()
    }
    return written
  }

  /** Writes every output whose kernel lies wholly inside the buffer. */
  private emitReady(output: Float32Array, written: number): number {
    let count = written
    while (this.lastTap() < this.length) {
      if (count >= output.length) throw new RangeError('output is too short; see maxOutputLength')
      output[count++] = this.sampleAtPosition()
      this.position += this.inputRateHz
    }
    return count
  }

  /** The last buffer index the next output's kernel reaches. */
  private lastTap(): number {
    return Math.floor((this.position + this.halfWidth) / this.outputRateHz)
  }

  // Distances are integers until the one division in kernelAt, so the result doesn't
  // depend on where the buffer happens to start.
  private sampleAtPosition(): number {
    let sum = 0
    const last = this.lastTap()
    for (let k = Math.ceil((this.position - this.halfWidth) / this.outputRateHz); k <= last; k++) {
      sum += this.buffer[k] * this.kernelAt(Math.abs(this.position - k * this.outputRateHz))
    }
    return sum
  }

  private kernelAt(scaledDistance: number): number {
    const x = (scaledDistance * TABLE_POINTS_PER_SAMPLE) / this.outputRateHz
    const i = Math.floor(x)
    if (i + 1 >= this.kernel.length) return 0
    const f = x - i
    return this.kernel[i] * (1 - f) + this.kernel[i + 1] * f
  }

  /** Drops samples no future output's kernel will reach. */
  private discardConsumed(): void {
    const keepFrom = Math.ceil((this.position - this.halfWidth) / this.outputRateHz)
    if (keepFrom <= 0) return
    this.buffer.copyWithin(0, keepFrom, this.length)
    this.length -= keepFrom
    this.position -= keepFrom * this.outputRateHz
  }
}

/**
 * Tabulates one side of a Blackman-windowed sinc low-pass, `cutoff` in cycles per input
 * sample, at TABLE_POINTS_PER_SAMPLE points per sample out to `halfWidth` samples.
 */
function buildKernel(halfWidth: number, cutoff: number): Float32Array {
  const table = new Float32Array(Math.ceil(halfWidth * TABLE_POINTS_PER_SAMPLE) + 1)
  for (let i = 0; i < table.length; i++) {
    const d = i / TABLE_POINTS_PER_SAMPLE
    const x = 2 * cutoff * d
    const sinc = x === 0 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x)
    const w = Math.min(d / halfWidth, 1)
    const blackman = 0.42 + 0.5 * Math.cos(Math.PI * w) + 0.08 * Math.cos(2 * Math.PI * w)
    table[i] = 2 * cutoff * sinc * blackman
  }
  return table
}
