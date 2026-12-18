/** Anything on the song's timeline: a chord event or a section. */
type Span = { start_time: number; end_time: number }

/**
 * Index of the last span starting at or before `t` (seconds), or -1 if none does.
 *
 * Spans are time-ordered and non-overlapping (segment() and find_sections() guarantee
 * it), so this is a binary search.
 */
export function lastStartingAtOrBefore(spans: readonly Span[], t: number): number {
  let low = 0
  let high = spans.length - 1
  let found = -1
  while (low <= high) {
    const mid = (low + high) >> 1
    if (spans[mid].start_time <= t) {
      found = mid
      low = mid + 1
    } else {
      high = mid - 1
    }
  }
  return found
}

/**
 * The span (a chord or a section) playing at time `t` (seconds), or null in a gap or
 * outside the song. A start time counts as inside its span; an end time does not.
 */
export function spanAt<T extends Span>(spans: readonly T[], t: number): T | null {
  const index = lastStartingAtOrBefore(spans, t)
  if (index === -1) return null
  const span = spans[index]
  return t < span.end_time ? span : null
}
