import type { ChordEvent } from '../api/generated-types'
import { LoopControls } from '../player/LoopControls'
import { loopFromChords, type Loop } from '../player/loop'
import { LookAhead } from './LookAhead'
import { Timeline } from './Timeline'
import { ViewToggle, type ChartView } from './ViewToggle'

/** What practising a song needs; absent while recording. */
export type Practice = {
  loop: Loop | null
  onLoopChange: (loop: Loop | null) => void
  playbackRate: number
}

type ChordPanelProps = {
  events: readonly ChordEvent[]
  /** Chords ending after this are provisional; null when the whole chart is final. */
  committedUntil: number | null
  currentTime: number
  view: ChartView
  onViewChange: (view: ChartView) => void
  practice: Practice | null
}

/**
 * The chord panel (ADR-0038). For a song: the view toggle, look-ahead, timeline and loop
 * controls. While recording (no `practice`), only the toggle and the timeline, with a
 * line until the first chords arrive and a note on dashed (provisional) chords. A song
 * kept from a failed recording notes any dashed chords left (ADR-0043).
 */
export function ChordPanel({
  events,
  committedUntil,
  currentTime,
  view,
  onViewChange,
  practice,
}: ChordPanelProps) {
  return (
    <section className="chord-panel" aria-label="Chords">
      <div className="chord-panel-header">
        <ViewToggle view={view} onViewChange={onViewChange} />
      </div>
      {practice && (
        <LookAhead events={events} currentTime={currentTime} playbackRate={practice.playbackRate} />
      )}
      {!practice && events.length === 0 && (
        <p className="panel-note">First chords in a few seconds…</p>
      )}
      {/* Keyed by view: a click remembered in one view must not extend a range in the other. */}
      <Timeline
        key={view}
        events={events}
        currentTime={currentTime}
        loop={practice?.loop ?? null}
        committedUntil={committedUntil}
        onSelectChords={
          practice
            ? (first, last) => practice.onLoopChange(loopFromChords(events, first, last))
            : undefined
        }
      />
      {!practice && <p className="panel-note">Dashed chords may still change.</p>}
      {practice && committedUntil !== null && events.some((e) => e.end_time > committedUntil) && (
        <p className="panel-note">Dashed chords weren't confirmed before the recording ended.</p>
      )}
      {practice && (
        <LoopControls
          events={events}
          currentTime={currentTime}
          loop={practice.loop}
          onLoopChange={practice.onLoopChange}
        />
      )}
    </section>
  )
}
