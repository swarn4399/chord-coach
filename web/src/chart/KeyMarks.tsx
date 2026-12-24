import type { KeyStretch } from '../api/generated-types'
import { keyName } from './symbol'

type KeyMarksProps = {
  keys: readonly KeyStretch[]
  pxPerSecond: number
}

/**
 * A labelled line on the timeline where each key change starts (ADR-0057), so a change
 * can be seen coming. The first stretch has none: the panel's header names it.
 */
export function KeyMarks({ keys, pxPerSecond }: KeyMarksProps) {
  return keys.slice(1).map((stretch) => (
    <div
      key={stretch.start_time}
      className="key-mark"
      style={{ left: stretch.start_time * pxPerSecond }}
    >
      <span className="key-mark-label">→ {keyName(stretch.key)}</span>
    </div>
  ))
}
