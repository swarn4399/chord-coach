import { useMemo, useState } from 'react'
import type {
  ChordEvent,
  ChordLabel,
  Correction,
  KeyStretch,
  Pattern,
  Section,
} from '../api/generated-types'
import { LoopControls } from '../player/LoopControls'
import { loopFromChords, loopFromSections, type Loop } from '../player/loop'
import { ExplanationCard } from '../theory/ExplanationCard'
import { useTheory } from '../theory/useTheory'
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
  /** The Simple view's named progressions (ADR-0062); empty without keys. */
  patterns?: readonly Pattern[]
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
 * chord" opens the fix panel for the one chord looped (ADR-0054). The Theory switch, once
 * there are keys, shows the numerals and the pattern lane; a pattern clicked is looped and
 * explained in a card (ADR-0062).
 */
export function ChordPanel({
  events,
  sections,
  keys = [],
  labels = [],
  patterns = [],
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
  const [theory, setTheory] = useTheory()
  const labelOf = useMemo(() => {
    const shown = theory ? labels : labels.map((label) => ({ ...label, numeral: '' }))
    const byChord = new Map(events.map((event, index) => [event, shown[index]]))
    return (event: ChordEvent) => byChord.get(event)
  }, [events, labels, theory])
  // The span of the chord the fix panel is open for: looping another chord closes it.
  const [fixingSpan, setFixingSpan] = useState<string | null>(null)
  const target = practice && fixes ? chordInLoop(events, practice.loop) : undefined
  const targetSpan = target && `${target.start_time}-${target.end_time}`
  const closeAfter = async (request: Promise<void>) => {
    await request
    setFixingSpan(null)
  }
  // The span of the pattern whose card is open: looping anything else closes it.
  const [explainedSpan, setExplainedSpan] = useState<string | null>(null)
  const loop = practice?.loop
  const explained =
    theory && loop && explainedSpan === `${loop.start}-${loop.end}`
      ? patterns.find((p) => p.start_time === loop.start && p.end_time === loop.end)
      : undefined
  const pickPattern = (picked: Practice, { start_time: start, end_time: end }: Pattern) => {
    setExplainedSpan(`${start}-${end}`)
    picked.onLoopPicked({ start, end })
  }
  const toggleTheory = () => {
    setTheory(!theory)
    setExplainedSpan(null)
  }
  return (
    <section className="chord-panel" aria-label="Chords">
      <div className="chord-panel-header">
        {stretch && <span className="song-key">Key: {keyName(stretch)}</span>}
        {keys.length > 0 && (
          <button
            type="button"
            className="theory-switch"
            aria-pressed={theory}
            onClick={toggleTheory}
          >
            Theory
          </button>
        )}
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
        patterns={theory ? patterns : []}
        onSelectPattern={practice ? (pattern) => pickPattern(practice, pattern) : undefined}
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
      {explained && (
        <ExplanationCard
          key={explainedSpan}
          pattern={explained}
          keyName={keyName(keys[Math.max(lastStartingAtOrBefore(keys, explained.start_time), 0)])}
          onClose={() => setExplainedSpan(null)}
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
