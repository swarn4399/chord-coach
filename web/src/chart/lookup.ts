import type { ChordEvent } from '../api/generated-types'

/**
 * Index of the last event starting at or before `t` (seconds), or -1 if none does.
 *
 * Events are time-ordered and non-overlapping (segment() guarantees it), so this is a
 * binary search.
 */
export function lastStartingAtOrBefore(events: readonly ChordEvent[], t: number): number {
  let low = 0
  let high = events.length - 1
  let found = -1
  while (low <= high) {
    const mid = (low + high) >> 1
    if (events[mid].start_time <= t) {
      found = mid
      low = mid + 1
    } else {
      high = mid - 1
    }
  }
  return found
}

/**
 * The chord playing at time `t` (seconds), or null in a gap or outside the song. A start
 * time counts as inside its chord; an end time does not.
 */
export function chordAt(events: readonly ChordEvent[], t: number): ChordEvent | null {
  const index = lastStartingAtOrBefore(events, t)
  if (index === -1) return null
  const event = events[index]
  return t < event.end_time ? event : null
}
