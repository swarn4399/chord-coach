import { describe, expect, it } from 'vitest'
import type { ChordEvent, Correction } from '../api/generated-types'
import { chordInLoop, fixOf } from './fixes'

const chord = (start: number, end: number, root = 0): ChordEvent => ({
  start_time: start,
  end_time: end,
  root_pitch_class: root,
  quality: 'maj',
})

const fix = (start: number, end: number): Correction => ({
  id: 'c1',
  analysis_id: 'a1',
  original: chord(start, end, 7),
  corrected: chord(start, end, 9),
  created_at: '2026-12-21T12:00:00Z',
})

const CHART = [chord(0, 2), chord(2, 4, 7), chord(4, 6, 5)]

describe('chordInLoop', () => {
  it('finds the chord a loop covers exactly', () => {
    expect(chordInLoop(CHART, { start: 2, end: 4 })).toBe(CHART[1])
  })

  it('finds nothing for no loop, or a loop over several chords or part of one', () => {
    expect(chordInLoop(CHART, null)).toBeUndefined()
    expect(chordInLoop(CHART, { start: 0, end: 4 })).toBeUndefined()
    expect(chordInLoop(CHART, { start: 2.5, end: 4 })).toBeUndefined()
  })
})

describe('fixOf', () => {
  it('finds the fix with the chord’s span, or inside a longer Simple chord', () => {
    const fixed = fix(2, 4)

    expect(fixOf(CHART[1], [fixed])).toBe(fixed)
    expect(fixOf(chord(0, 6), [fixed])).toBe(fixed)
  })

  it('finds nothing for a chord without a fix', () => {
    expect(fixOf(CHART[0], [fix(2, 4)])).toBeUndefined()
  })
})
