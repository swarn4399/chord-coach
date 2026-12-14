// Gathers the worklet's resampled output into fixed-size batches (~100 ms), so the page
// gets ~10 messages a second instead of one per 128-frame block (ADR-0040).

/**
 * Fills batches of `size` samples and hands each full one to `emit`. Each batch is a
 * fresh array, so `emit` may keep it or transfer its buffer; that is the only
 * allocation, once per batch. A partly filled batch is held until it fills.
 */
export class Batcher {
  private readonly size: number
  private readonly emit: (batch: Float32Array) => void
  private batch: Float32Array
  private filled = 0

  constructor(size: number, emit: (batch: Float32Array) => void) {
    this.size = size
    this.emit = emit
    this.batch = new Float32Array(size)
  }

  /** Adds the first `count` samples of `samples`. */
  push(samples: Float32Array, count: number): void {
    for (let i = 0; i < count; i++) {
      this.batch[this.filled++] = samples[i]
      if (this.filled === this.size) {
        this.emit(this.batch)
        this.batch = new Float32Array(this.size)
        this.filled = 0
      }
    }
  }
}
