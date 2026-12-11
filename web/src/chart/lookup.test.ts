import { describe, expect, it } from 'vitest'
import type { ChordEvent } from '../api/generated-types'
import { chordAt } from './lookup'

// Task 2.2's gate: the time -> chord lookup the synced chart highlights from.
const chord = (start_time: number, end_time: number, root_pitch_class: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class,
  quality: 'maj',
})

// C 1.0-3.0 | F 3.0-4.5 | gap | G 6.0-8.0
const events = [chord(1.0, 3.0, 0), chord(3.0, 4.5, 5), chord(6.0, 8.0, 7)]

describe('chordAt', () => {
  it.each([
    ['before the first chord', 0.5, null],
    ['at a chord start (inclusive)', 1.0, 0],
    ['inside a chord', 2.2, 0],
    ['at a boundary: the next chord wins', 3.0, 5],
    ['just before a chord ends', 4.49, 5],
    ['at a chord end before a gap (exclusive)', 4.5, null],
    ['in a gap', 5.0, null],
    ['inside the last chord', 7.9, 7],
    ['at the very end', 8.0, null],
    ['after the song', 100, null],
  ])('%s (t=%s)', (_name, t, expectedRoot) => {
    expect(chordAt(events, t)?.root_pitch_class ?? null).toBe(expectedRoot)
  })

  it('returns null for an empty chart', () => {
    expect(chordAt([], 1.0)).toBeNull()
  })
})
