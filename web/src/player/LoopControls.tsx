import { useState } from 'react'
import type { ChordEvent } from '../api/generated-types'
import { formatTime, loopFromAB, snapToChordBoundary, type Loop } from './loop'

type LoopControlsProps = {
  events: readonly ChordEvent[]
  currentTime: number
  loop: Loop | null
  onLoopChange: (loop: Loop | null) => void
  /** "Fix chord", for a saved song: enabled when the loop is exactly one chord (ADR-0054). */
  fixChord?: { enabled: boolean; onClick: () => void }
}

/**
 * "Set A" / "Set B" at the playback position, snapped to chord changes, and "Clear"; for a
 * saved song, "Fix chord".
 */
export function LoopControls({
  events,
  currentTime,
  loop,
  onLoopChange,
  fixChord,
}: LoopControlsProps) {
  const [pointA, setPointA] = useState<number | null>(null)

  const setB = () => {
    if (pointA === null) return
    onLoopChange(loopFromAB(pointA, snapToChordBoundary(events, currentTime)))
    setPointA(null)
  }
  const clear = () => {
    setPointA(null)
    onLoopChange(null)
  }

  return (
    <>
      <div className="loop-controls">
      <button type="button" onClick={() => setPointA(snapToChordBoundary(events, currentTime))}>
        Set A
      </button>
      <button type="button" onClick={setB} disabled={pointA === null}>
        Set B
      </button>
      <button type="button" onClick={clear}>
        Clear loop
      </button>
      <span aria-label="Loop">
        {loop ? `Loop ${formatTime(loop.start)} – ${formatTime(loop.end)}` : 'No loop'}
      </span>
      {fixChord && (
        <>
          <button type="button" onClick={fixChord.onClick} disabled={!fixChord.enabled}>
            Fix chord
          </button>
          {!fixChord.enabled && <span className="fix-hint">Click one chord to fix it.</span>}
        </>
      )}
      </div>
      <p className="loop-hint">
        Loop a passage: press Set A, then Set B, or click a chord or a section on the
        timeline and shift-click another. Space plays and pauses.
      </p>
    </>
  )
}
