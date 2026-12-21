import { useState } from 'react'
import type { ChordEvent, Correction } from '../api/generated-types'
import { QUALITIES, SIMPLE_QUALITIES } from '../api/generated-vocab'
import { formatTime } from '../player/loop'
import { ROOT_NAMES, chordSymbol } from './symbol'
import type { ChartView } from './ViewToggle'

type FixPanelProps = {
  chord: ChordEvent
  view: ChartView
  /** The chord's fix, if it has one: offered for undo. */
  fix: Correction | undefined
  /** Reject with a reason to show it in the panel. */
  onFix: (root: number, quality: string) => Promise<void>
  onUndo: (fix: Correction) => Promise<void>
  onCancel: () => void
}

/**
 * Fixing one chord (ADR-0054): the model's next-best chords, best first and without
 * percentages; "Other…" for any root and then any quality, the Simple ones in the Simple
 * view, opening on the chord's own root since the quality is what the model most often
 * gets wrong; and undo for a chord already fixed.
 */
export function FixPanel({ chord, view, fix, onFix, onUndo, onCancel }: FixPanelProps) {
  const [other, setOther] = useState(false)
  const [root, setRoot] = useState(chord.root_pitch_class)
  const [error, setError] = useState<string | null>(null)
  const qualities = view === 'simple' ? SIMPLE_QUALITIES : QUALITIES

  const attempt = async (request: Promise<void>) => {
    try {
      await request
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure))
    }
  }

  return (
    <section className="fix-panel" aria-label="Fix chord">
      <h3>
        Fix {chordSymbol(chord)} ({formatTime(chord.start_time)} – {formatTime(chord.end_time)})
      </h3>
      <div className="fix-choices">
        {(chord.alternatives ?? []).map((alternative) => (
          <button
            type="button"
            key={chordSymbol(alternative)}
            onClick={() => attempt(onFix(alternative.root_pitch_class, alternative.quality))}
          >
            {chordSymbol(alternative)}
          </button>
        ))}
        <button type="button" aria-expanded={other} onClick={() => setOther(true)}>
          Other…
        </button>
        {fix && (
          <button type="button" onClick={() => attempt(onUndo(fix))}>
            Undo fix (was {chordSymbol(fix.original)})
          </button>
        )}
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
      {other && (
        <div className="fix-picker" role="group" aria-label="Root">
          {ROOT_NAMES.map((name, pitchClass) => (
            <button
              type="button"
              key={name}
              aria-pressed={root === pitchClass}
              onClick={() => setRoot(pitchClass)}
            >
              {name}
            </button>
          ))}
        </div>
      )}
      {other && (
        <div className="fix-picker" role="group" aria-label="Quality">
          {qualities.map((quality) => (
            <button type="button" key={quality} onClick={() => attempt(onFix(root, quality))}>
              {chordSymbol({ root_pitch_class: root, quality })}
            </button>
          ))}
        </div>
      )}
      {error && <p className="error">{error}</p>}
    </section>
  )
}
