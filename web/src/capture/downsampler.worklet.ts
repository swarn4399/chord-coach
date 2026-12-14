// Runs on the audio thread: mono mixdown -> 22.05 kHz -> ~100 ms batches posted to the
// page (ADR-0039, ADR-0040). Loaded by mic.ts through Vite's `?worker&url`.
import { Batcher } from './batch'
import { mixToMono, Resampler, TARGET_SAMPLE_RATE_HZ } from './resample'

// The AudioWorklet scope's globals; TypeScript's DOM library doesn't have them.
declare const sampleRate: number
declare class AudioWorkletProcessor {
  readonly port: MessagePort
}
declare function registerProcessor(name: string, processor: new () => AudioWorkletProcessor): void

/** The frames per `process` call (the Web Audio render quantum). */
const RENDER_QUANTUM = 128
const BATCH_SAMPLES = TARGET_SAMPLE_RATE_HZ / 10

class DownsamplerProcessor extends AudioWorkletProcessor {
  private readonly resampler = new Resampler(sampleRate)
  private readonly mono = new Float32Array(RENDER_QUANTUM)
  private readonly resampled = new Float32Array(this.resampler.maxOutputLength(RENDER_QUANTUM))
  private readonly batcher = new Batcher(BATCH_SAMPLES, (batch) =>
    this.port.postMessage(batch, [batch.buffer]),
  )

  process(inputs: Float32Array[][]): boolean {
    if (mixToMono(inputs[0], this.mono) > 0) {
      this.batcher.push(this.resampled, this.resampler.process(this.mono, this.resampled))
    }
    return true
  }
}

// mic.ts creates the node by this name.
registerProcessor('downsampler', DownsamplerProcessor)
