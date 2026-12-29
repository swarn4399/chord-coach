import type { Pattern } from '../api/generated-types'
import { spanAt } from '../chart/lookup'
import type { Loop } from '../player/loop'
import { patternTitle } from './patternTitle'

type PatternLaneProps = {
  patterns: readonly Pattern[]
  currentTime: number
  loop: Loop | null
  pxPerSecond: number
  onSelectPattern: (pattern: Pattern) => void
}

/**
 * The named progressions as a lane between the sections and the chord blocks, on the same
 * scale (ADR-0062). Marked like sections when playing or in the loop. Two patterns may
 * share a chord: the later one is drawn over it.
 */
export function PatternLane({
  patterns,
  currentTime,
  loop,
  pxPerSecond,
  onSelectPattern,
}: PatternLaneProps) {
  const current = spanAt(patterns, currentTime)
  return patterns.map((pattern) => {
    const classes = ['pattern-block']
    if (pattern === current) classes.push('current')
    if (loop && pattern.start_time >= loop.start && pattern.end_time <= loop.end) {
      classes.push('in-loop')
    }
    return (
      <button
        type="button"
        key={pattern.start_time}
        className={classes.join(' ')}
        onClick={() => onSelectPattern(pattern)}
        style={{
          left: pattern.start_time * pxPerSecond,
          width: (pattern.end_time - pattern.start_time) * pxPerSecond,
        }}
      >
        {patternTitle(pattern)}
        {pattern.repeats > 1 && ` ×${pattern.repeats}`}
      </button>
    )
  })
}
