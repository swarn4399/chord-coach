import { useState } from 'react'
import type { ChordEvent, ChordLabel, Correction } from '../api/generated-types'
import { QUALITIES, SIMPLE_QUALITIES } from '../api/generated-vocab'
import { formatTime } from '../player/loop'
import { ROOT_NAMES, chordSymbol } from './symbol'
import { useDismiss } from './useDismiss'
import type { ChartView } from './ViewToggle'

type FixPanelProps = {
  chord: ChordEvent
  /** The chord's spelled root and numeral, if the chart has keys (ADR-0059). */
  label?: ChordLabel
  /** How roots are usually spelled in the chord's key: its suggestions and Other… roots. */
  rootNames?: readonly string[]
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
 * gets wrong; and undo for a chord already fixed. Chords are spelled for the key; other
 * than the chord itself, in the key's usual spelling (ADR-0059).
 */
export function FixPanel({
  chord,
  label,
  rootNames = ROOT_NAMES,
  view,
  fix,
  onFix,
  onUndo,
  onCancel,
}: FixPanelProps) {
  useDismiss(onCancel)
  const [other, setOther] = useState(false)
  const [root, setRoot] = useState(chord.root_pitch_class)
  const [error, setError] = useState<string | null>(null)
  const qualities = view === 'simple' ? SIMPLE_QUALITIES : QUALITIES
  const name = (other: Pick<ChordEvent, 'root_pitch_class' | 'quality'>) =>
    chordSymbol(other, rootNames[other.root_pitch_class])
  const own = chordSymbol(chord, label?.root_name ?? rootNames[chord.root_pitch_class])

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
        Fix {own} ({formatTime(chord.start_time)} – {formatTime(chord.end_time)})
      </h3>
      <div className="fix-choices">
        {(chord.alternatives ?? []).map((alternative) => (
          <button
            type="button"
            key={name(alternative)}
            onClick={() => attempt(onFix(alternative.root_pitch_class, alternative.quality))}
          >
            {name(alternative)}
          </button>
        ))}
        <button type="button" aria-expanded={other} onClick={() => setOther(true)}>
          Other…
        </button>
        {fix && (
          <button type="button" onClick={() => attempt(onUndo(fix))}>
            Undo fix (was {name(fix.original)})
          </button>
        )}
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
      {other && (
        <div className="fix-picker" role="group" aria-label="Root">
          {rootNames.map((rootName, pitchClass) => (
            <button
              type="button"
              key={pitchClass}
              aria-pressed={root === pitchClass}
              onClick={() => setRoot(pitchClass)}
            >
              {rootName}
            </button>
          ))}
        </div>
      )}
      {other && (
        <div className="fix-picker" role="group" aria-label="Quality">
          {qualities.map((quality) => (
            <button type="button" key={quality} onClick={() => attempt(onFix(root, quality))}>
              {name({ root_pitch_class: root, quality })}
            </button>
          ))}
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}
