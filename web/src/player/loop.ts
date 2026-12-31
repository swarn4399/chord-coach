import type { ChordEvent, Section } from '../api/generated-types'

export type Loop = { start: number; end: number }

/** A time as m:ss.s, e.g. "1:02.0". */
export const formatTime = (seconds: number): string => {
  const minutes = Math.floor(seconds / 60)
  return `${minutes}:${(seconds - minutes * 60).toFixed(1).padStart(4, '0')}`
}

/** The chord start or end time nearest to `t`, or `t` itself for an empty chart. */
export function snapToChordBoundary(events: readonly ChordEvent[], t: number): number {
  let nearest = t
  let bestDistance = Infinity
  for (const event of events) {
    for (const boundary of [event.start_time, event.end_time]) {
      const distance = Math.abs(boundary - t)
      if (distance < bestDistance) {
        bestDistance = distance
        nearest = boundary
      }
    }
  }
  return nearest
}

/** A loop between two points in either order, or null if they coincide. */
export function loopFromAB(a: number, b: number): Loop | null {
  if (a === b) return null
  return { start: Math.min(a, b), end: Math.max(a, b) }
}

/** A loop covering exactly the chords from index `i` to index `j`, in either order. */
export function loopFromChords(events: readonly ChordEvent[], i: number, j: number): Loop {
  return spanning(events, i, j)
}

/** A loop covering exactly the sections from index `i` to index `j`, in either order. */
export function loopFromSections(sections: readonly Section[], i: number, j: number): Loop {
  return spanning(sections, i, j)
}

function spanning(
  spans: readonly { start_time: number; end_time: number }[],
  i: number,
  j: number,
): Loop {
  const first = spans[Math.min(i, j)]
  const last = spans[Math.max(i, j)]
  return { start: first.start_time, end: last.end_time }
}

/** Whether a chord, section or pattern lies wholly inside the loop. */
export function isInLoop(
  span: { start_time: number; end_time: number },
  loop: Loop | null,
): boolean {
  return loop !== null && span.start_time >= loop.start && span.end_time <= loop.end
}

/** Where playback should jump to at time `t`: the loop start once the end is reached. */
export function loopRestart(loop: Loop | null, t: number): number | null {
  return loop !== null && t >= loop.end ? loop.start : null
}
