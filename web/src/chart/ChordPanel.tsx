import { useMemo, useState } from 'react'
import type {
  ChordEvent,
  ChordLabel,
  Correction,
  KeyStretch,
  Section,
} from '../api/generated-types'
import { LoopControls } from '../player/LoopControls'
import { loopFromChords, loopFromSections, type Loop } from '../player/loop'
import { chordInLoop, fixOf } from './fixes'
import { FixPanel } from './FixPanel'
import { LookAhead } from './LookAhead'
import { lastStartingAtOrBefore } from './lookup'
import { keyName, rootNamesAt } from './symbol'
import { Timeline } from './Timeline'
import { ViewToggle, type ChartView } from './ViewToggle'

/** What practising a song needs; absent while recording. */
export type Practice = {
  loop: Loop | null
  /** Set A/B and Clear: the loop changes, playback doesn't move. */
  onLoopChange: (loop: Loop | null) => void
  /** A chord or section clicked on the timeline: loop it and jump to its start (ADR-0046). */
  onLoopPicked: (loop: Loop) => void
  playbackRate: number
}

/** Fixing chords, for a saved song (ADR-0054). Each call rejects with a reason on failure. */
export type Fixes = {
  corrections: readonly Correction[]
  onFix: (chord: ChordEvent, root: number, quality: string) => Promise<void>
  onUndo: (fix: Correction) => Promise<void>
}

type ChordPanelProps = {
  events: readonly ChordEvent[]
  /** The finished song's sections (ADR-0045); empty while recording. */
  sections: readonly Section[]
  /** The song's key stretches (ADR-0057); empty while recording. */
  keys?: readonly KeyStretch[]
  /** One per chord of `events`: its spelled root and numeral (ADR-0059); empty without keys. */
  labels?: readonly ChordLabel[]
  /** Chords ending after this are provisional; null when the whole chart is final. */
  committedUntil: number | null
  currentTime: number
  view: ChartView
  onViewChange: (view: ChartView) => void
  practice: Practice | null
  /** Absent for a chart that isn't saved, or while recording. */
  fixes?: Fixes | null
}

/**
 * The chord panel (ADR-0038). For a song: the view toggle, look-ahead, timeline (with its
 * section lane and key changes) and loop controls, with the key at the playhead beside the
 * toggle. While recording (no `practice`), only the toggle and the timeline, with a line
 * until the first chords arrive and a note on dashed (provisional) chords. A song kept from a failed recording notes any dashed chords left
 * (ADR-0043). A saved upload opened without its file (no `practice`, a final chart) shows
 * just the toggle and the timeline (ADR-0052). A saved song's chords can be fixed: "Fix
 * chord" opens the fix panel for the one chord looped (ADR-0054).
 */
export function ChordPanel({
  events,
  sections,
  keys = [],
  labels = [],
  committedUntil,
  currentTime,
  view,
  onViewChange,
  practice,
  fixes = null,
}: ChordPanelProps) {
  const live = !practice && committedUntil !== null
  // Stretches are back to back, so only before the first or after the last is none playing:
  // show the first, or keep the last.
  const stretch = keys[Math.max(lastStartingAtOrBefore(keys, currentTime), 0)]
  const labelOf = useMemo(() => {
    const byChord = new Map(events.map((event, index) => [event, labels[index]]))
    return (event: ChordEvent) => byChord.get(event)
  }, [events, labels])
  // The span of the chord the fix panel is open for: looping another chord closes it.
  const [fixingSpan, setFixingSpan] = useState<string | null>(null)
  const target = practice && fixes ? chordInLoop(events, practice.loop) : undefined
  const targetSpan = target && `${target.start_time}-${target.end_time}`
  const closeAfter = async (request: Promise<void>) => {
    await request
    setFixingSpan(null)
  }
  return (
    <section className="chord-panel" aria-label="Chords">
      <div className="chord-panel-header">
        {stretch && <span className="song-key">Key: {keyName(stretch)}</span>}
        <ViewToggle view={view} onViewChange={onViewChange} />
      </div>
      {practice && (
        <LookAhead
          events={events}
          currentTime={currentTime}
          playbackRate={practice.playbackRate}
          labelOf={labelOf}
          keys={keys}
        />
      )}
      {live && events.length === 0 && <p className="panel-note">First chords in a few seconds…</p>}
      {/* Keyed by view: a click remembered in one view must not extend a range in the other. */}
      <Timeline
        key={view}
        events={events}
        currentTime={currentTime}
        loop={practice?.loop ?? null}
        committedUntil={committedUntil}
        onSelectChords={
          practice
            ? (first, last) => practice.onLoopPicked(loopFromChords(events, first, last))
            : undefined
        }
        sections={sections}
        corrections={fixes?.corrections}
        keys={keys}
        labelOf={labelOf}
        onSelectSections={
          practice
            ? (first, last) => practice.onLoopPicked(loopFromSections(sections, first, last))
            : undefined
        }
      />
      {live && <p className="panel-note">Dashed chords may still change.</p>}
      {practice && committedUntil !== null && events.some((e) => e.end_time > committedUntil) && (
        <p className="panel-note">Dashed chords weren't confirmed before the recording ended.</p>
      )}
      {practice && (
        <LoopControls
          events={events}
          currentTime={currentTime}
          loop={practice.loop}
          onLoopChange={practice.onLoopChange}
          fixChord={
            fixes
              ? { enabled: target !== undefined, onClick: () => setFixingSpan(targetSpan ?? null) }
              : undefined
          }
        />
      )}
      {fixes && target && fixingSpan === targetSpan && (
        <FixPanel
          key={targetSpan}
          chord={target}
          label={labelOf(target)}
          rootNames={rootNamesAt(keys, target.start_time)}
          view={view}
          fix={fixOf(target, fixes.corrections)}
          onFix={(root, quality) => closeAfter(fixes.onFix(target, root, quality))}
          onUndo={(fix) => closeAfter(fixes.onUndo(fix))}
          onCancel={() => setFixingSpan(null)}
        />
      )}
    </section>
  )
}
