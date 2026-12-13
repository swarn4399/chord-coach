import type { ChordEvent } from '../api/generated-types'
import { chordAt, lastStartingAtOrBefore } from './lookup'

const UPCOMING_COUNT = 3

export type LookAhead = {
  current: ChordEvent | null
  upcoming: ChordEvent[]
  secondsToNext: number | null
}

/**
 * What a player needs at time `t`: the chord now (null in a gap), the next few chords
 * that start after `t`, and the seconds until the next of them (null after the last).
 */
export function lookAhead(events: readonly ChordEvent[], t: number): LookAhead {
  const firstUpcoming = lastStartingAtOrBefore(events, t) + 1
  const upcoming = events.slice(firstUpcoming, firstUpcoming + UPCOMING_COUNT)
  return {
    current: chordAt(events, t),
    upcoming,
    secondsToNext: upcoming.length > 0 ? upcoming[0].start_time - t : null,
  }
}
