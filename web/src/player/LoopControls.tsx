import { useState } from 'react'
import type { ChordEvent } from '../api/generated-types'
import { loopFromAB, snapToChordBoundary, type Loop } from './loop'

type LoopControlsProps = {
  events: readonly ChordEvent[]
  currentTime: number
  loop: Loop | null
  onLoopChange: (loop: Loop | null) => void
}

const formatTime = (seconds: number): string => {
  const minutes = Math.floor(seconds / 60)
  return `${minutes}:${(seconds - minutes * 60).toFixed(1).padStart(4, '0')}`
}

/** "Set A" / "Set B" at the playback position, snapped to chord changes, and "Clear". */
export function LoopControls({ events, currentTime, loop, onLoopChange }: LoopControlsProps) {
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
      </div>
      <p className="loop-hint">
        Loop a passage: press Set A, then Set B, or click a chord or a section on the
        timeline and shift-click another.
      </p>
    </>
  )
}
