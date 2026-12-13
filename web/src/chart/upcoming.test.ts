import { describe, expect, it } from 'vitest'
import type { ChordEvent } from '../api/generated-types'
import { lookAhead } from './upcoming'

const chord = (start_time: number, end_time: number, root_pitch_class: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class,
  quality: 'maj',
})

// C 1-3 | F 3-4.5 | gap | G 6-8 | A 8-9 | B 9-10
const events = [
  chord(1, 3, 0),
  chord(3, 4.5, 5),
  chord(6, 8, 7),
  chord(8, 9, 9),
  chord(9, 10, 11),
]

const roots = (list: ChordEvent[]) => list.map((e) => e.root_pitch_class)

describe('lookAhead', () => {
  it.each([
    // name, t, current root, upcoming roots, seconds to next
    ['before the first chord', 0.5, null, [0, 5, 7], 0.5],
    ['mid-chord', 2.0, 0, [5, 7, 9], 1.0],
    ['exactly on a boundary', 3.0, 5, [7, 9, 11], 3.0],
    ['in a gap', 5.0, null, [7, 9, 11], 1.0],
    ['fewer than three left', 8.5, 9, [11], 0.5],
    ['in the last chord', 9.5, 11, [], null],
    ['after the song', 12, null, [], null],
  ])('%s (t=%s)', (_name, t, currentRoot, upcomingRoots, secondsToNext) => {
    const result = lookAhead(events, t)

    expect(result.current?.root_pitch_class ?? null).toBe(currentRoot)
    expect(roots(result.upcoming)).toEqual(upcomingRoots)
    if (secondsToNext === null) {
      expect(result.secondsToNext).toBeNull()
    } else {
      expect(result.secondsToNext).toBeCloseTo(secondsToNext)
    }
  })
})
