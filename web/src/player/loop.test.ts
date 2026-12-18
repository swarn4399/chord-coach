import { describe, expect, it } from 'vitest'
import type { ChordEvent } from '../api/generated-types'
import {
  loopFromAB,
  loopFromChords,
  loopFromSections,
  loopRestart,
  snapToChordBoundary,
} from './loop'

const chord = (start_time: number, end_time: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class: 0,
  quality: 'maj',
})

// 1-3 | 3-4.5 | gap | 6-8
const events = [chord(1, 3), chord(3, 4.5), chord(6, 8)]

describe('snapToChordBoundary', () => {
  it.each([
    ['between boundaries, nearer the earlier', 3.6, 3],
    ['between boundaries, nearer the later', 4.0, 4.5],
    ['on a boundary', 6, 6],
    ['before the first chord', 0.2, 1],
    ['after the last chord', 20, 8],
  ])('%s (t=%s)', (_name, t, expected) => {
    expect(snapToChordBoundary(events, t)).toBe(expected)
  })

  it('leaves the time alone for an empty chart', () => {
    expect(snapToChordBoundary([], 2.5)).toBe(2.5)
  })
})

describe('loopFromAB', () => {
  it('orders the points', () => {
    expect(loopFromAB(6, 3)).toEqual({ start: 3, end: 6 })
  })

  it('returns null for equal points', () => {
    expect(loopFromAB(3, 3)).toBeNull()
  })
})

describe('loopFromChords', () => {
  it.each([
    ['one chord', 1, 1, { start: 3, end: 4.5 }],
    ['a forward range', 0, 2, { start: 1, end: 8 }],
    ['a reversed range', 2, 0, { start: 1, end: 8 }],
  ])('%s', (_name, i, j, expected) => {
    expect(loopFromChords(events, i, j)).toEqual(expected)
  })
})

describe('loopFromSections', () => {
  const sections = [
    { label: 'A', start_time: 0, end_time: 10 },
    { label: 'A', start_time: 10, end_time: 20 },
    { label: 'B', start_time: 20, end_time: 28 },
  ]

  it.each([
    ['one section', 2, 2, { start: 20, end: 28 }],
    ['a forward range', 0, 1, { start: 0, end: 20 }],
    ['a reversed range', 2, 0, { start: 0, end: 28 }],
  ])('%s', (_name, i, j, expected) => {
    expect(loopFromSections(sections, i, j)).toEqual(expected)
  })
})

describe('loopRestart', () => {
  const loop = { start: 3, end: 6 }

  it.each([
    ['inside the loop', 5.99, null],
    ['exactly at the end', 6, 3],
    ['past the end', 6.01, 3],
    ['before the loop', 1, null],
  ])('%s (t=%s)', (_name, t, expected) => {
    expect(loopRestart(loop, t)).toBe(expected)
  })

  it('never restarts without a loop', () => {
    expect(loopRestart(null, 100)).toBeNull()
  })
})
