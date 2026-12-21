// Finding what a fix applies to on the chart (ADR-0054).
import type { ChordEvent, Correction } from '../api/generated-types'
import type { Loop } from '../player/loop'

/** The one chord the loop covers exactly, as clicking a chord makes it; else undefined. */
export const chordInLoop = (events: readonly ChordEvent[], loop: Loop | null) =>
  loop === null
    ? undefined
    : events.find((event) => event.start_time === loop.start && event.end_time === loop.end)

/**
 * The fix inside a chord's span, if there is one. In the Detailed view a fixed chord has
 * exactly its fix's span; in the Simple view it may have merged with its neighbours.
 */
export const fixOf = (event: ChordEvent, corrections: readonly Correction[]) =>
  corrections.find(
    ({ corrected }) =>
      corrected.start_time >= event.start_time && corrected.end_time <= event.end_time,
  )
