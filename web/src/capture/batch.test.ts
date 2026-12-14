import { describe, expect, it } from 'vitest'
import { Batcher } from './batch'

/** Pushes 0, 1, 2, … in blocks of `blockSize`, `count` samples in all. */
const pushRamp = (batcher: Batcher, count: number, blockSize: number) => {
  const block = new Float32Array(blockSize)
  for (let start = 0; start < count; start += blockSize) {
    const n = Math.min(blockSize, count - start)
    for (let i = 0; i < n; i++) block[i] = start + i
    batcher.push(block, n)
  }
}

describe('Batcher', () => {
  // Kept batches are compared only at the end, so this also fails if one is overwritten.
  it('emits full batches that join up with nothing lost or repeated', () => {
    const batches: Float32Array[] = []
    pushRamp(
      new Batcher(2205, (batch) => batches.push(batch)),
      3 * 2205 + 100,
      59,
    )

    expect(batches.map((batch) => batch.length)).toEqual([2205, 2205, 2205])
    const joined = batches.flatMap((batch) => Array.from(batch))
    expect(joined).toEqual(Array.from({ length: 3 * 2205 }, (_, i) => i))
  })

  it('holds a partly filled batch', () => {
    const batches: Float32Array[] = []
    pushRamp(
      new Batcher(2205, (batch) => batches.push(batch)),
      2204,
      128,
    )
    expect(batches).toEqual([])
  })

  it('uses only the first `count` samples of a block', () => {
    const batches: Float32Array[] = []
    const batcher = new Batcher(2, (batch) => batches.push(batch))
    batcher.push(Float32Array.of(1, 2, 3), 1)
    batcher.push(Float32Array.of(4, 5, 6), 1)
    expect(batches).toEqual([Float32Array.of(1, 4)])
  })
})
