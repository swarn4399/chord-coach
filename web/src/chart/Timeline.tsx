import { useEffect, useRef, type MouseEvent } from 'react'
import type {
  ChordEvent,
  ChordLabel,
  Correction,
  KeyStretch,
  Pattern,
  Section,
} from '../api/generated-types'
import { isInLoop, type Loop } from '../player/loop'
import { PatternLane } from '../theory/PatternLane'
import { ChordName } from './ChordName'
import { fixOf } from './fixes'
import { KeyMarks } from './KeyMarks'
import { FOLLOW_PAUSE_MS, followScrollLeft, isUserSeek } from './follow'
import { spanAt } from './lookup'
import { SectionLane } from './SectionLane'
import { chordSymbol, rootNamesAt } from './symbol'
import { useLane } from './useLane'

const PX_PER_SECOND = 80

type TimelineProps = {
  events: readonly ChordEvent[]
  currentTime: number
  loop: Loop | null
  /** For a recording's chart: chords ending after this are provisional, drawn dashed. */
  committedUntil?: number | null
  /** A chord range was picked as the loop: click picks one, shift-click extends it.
   * Without it (while recording) the blocks can't be clicked. */
  onSelectChords?: (first: number, last: number) => void
  /** A finished song's sections, drawn as a lane above the chords; none, no lane. */
  sections?: readonly Section[]
  onSelectSections?: (first: number, last: number) => void
  /** The named progressions, drawn as a lane under the sections; none, no lane (ADR-0062). */
  patterns?: readonly Pattern[]
  onSelectPattern?: (pattern: Pattern) => void
  /** The user's fixes: a fixed chord is marked, with what the model said (ADR-0054). */
  corrections?: readonly Correction[]
  /** The song's key stretches: each change gets a labelled line (ADR-0057). */
  keys?: readonly KeyStretch[]
  /** A chord's spelled root and numeral, shown under its name (ADR-0059). */
  labelOf?: (event: ChordEvent) => ChordLabel | undefined
}

/**
 * The chord chart as a horizontal strip: one block per chord, as wide as it lasts, with
 * a playhead. The current chord is highlighted, passing chords are dimmed, chords inside
 * the loop are marked and chords the user fixed get a dot. A finished song's sections run
 * in a lane above the chords, its named progressions in one below that, and each key
 * change is marked with a labelled line. Each block names its chord spelled for the key,
 * with its numeral under it, cut short with an ellipsis when the block is too narrow
 * (ADR-0059).
 *
 * The strip follows the playhead: when it leaves the first three quarters of the visible
 * part, the strip scrolls to put it a quarter of the way in. Scrolling by hand stops the
 * following for a few seconds; a chord or section click or a seek brings it back at once,
 * while the loop restarting doesn't (ADR-0047). Moving along a strip with the arrow keys
 * holds it like scrolling does (ADR-0067).
 */
export function Timeline({
  events,
  currentTime,
  loop,
  committedUntil = null,
  onSelectChords,
  sections = [],
  onSelectSections,
  patterns = [],
  onSelectPattern,
  corrections = [],
  keys = [],
  labelOf = () => undefined,
}: TimelineProps) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const anchorRef = useRef<number | null>(null)
  // Following the playhead: when it may resume, where the strip last scrolled itself, and
  // the time it last saw (to spot seeks).
  const heldUntilRef = useRef(0)
  const ownScrollRef = useRef<number | null>(null)
  const previousTimeRef = useRef(currentTime)
  const current = spanAt(events, currentTime)
  const playheadX = currentTime * PX_PER_SECOND
  // While recording, the playhead runs ahead of the last chord analysed.
  const width = Math.max(events.at(-1)?.end_time ?? 0, currentTime) * PX_PER_SECOND
  const onLaneSelect = sections.length > 0 ? onSelectSections : undefined
  const onPatternSelect = patterns.length > 0 ? onSelectPattern : undefined
  const trackClasses = ['timeline-track']
  if (onLaneSelect) trackClasses.push('has-sections')
  if (onPatternSelect) trackClasses.push('has-patterns')

  useEffect(() => {
    const strip = scrollRef.current
    if (!strip) return
    if (isUserSeek(previousTimeRef.current, currentTime, loop)) heldUntilRef.current = 0
    previousTimeRef.current = currentTime
    if (Date.now() < heldUntilRef.current) return
    const target = followScrollLeft(playheadX, strip.scrollLeft, strip.clientWidth)
    if (target === null) return
    strip.scrollLeft = target
    ownScrollRef.current = strip.scrollLeft
  }, [currentTime, playheadX, loop])

  const holdFollowing = () => {
    heldUntilRef.current = Date.now() + FOLLOW_PAUSE_MS
  }
  const { lane, item } = useLane({
    label: 'Chords',
    spans: events,
    currentTime,
    loop,
    onMove: holdFollowing,
  })

  const onScroll = () => {
    const strip = scrollRef.current
    const own = ownScrollRef.current
    if (strip && (own === null || Math.abs(strip.scrollLeft - own) > 1)) {
      holdFollowing()
    }
  }

  const onBlockClick = (index: number, click: MouseEvent) => {
    const anchor = click.shiftKey && anchorRef.current !== null ? anchorRef.current : index
    anchorRef.current = anchor
    heldUntilRef.current = 0
    onSelectChords?.(anchor, index)
  }

  const onSectionClick = (first: number, last: number) => {
    heldUntilRef.current = 0
    onLaneSelect?.(first, last)
  }

  const onPatternClick = (pattern: Pattern) => {
    heldUntilRef.current = 0
    onPatternSelect?.(pattern)
  }

  return (
    // Firefox makes a scrolling box a Tab stop of its own; the strips inside are enough.
    <div
      className="timeline"
      ref={scrollRef}
      onScroll={onScroll}
      tabIndex={onSelectChords ? -1 : undefined}
    >
      <div className={trackClasses.join(' ')} style={{ width }}>
        {onLaneSelect && (
          <SectionLane
            sections={sections}
            currentTime={currentTime}
            loop={loop}
            pxPerSecond={PX_PER_SECOND}
            onSelectSections={onSectionClick}
            onMove={holdFollowing}
          />
        )}
        {onPatternSelect && (
          <PatternLane
            patterns={patterns}
            currentTime={currentTime}
            loop={loop}
            pxPerSecond={PX_PER_SECOND}
            onSelectPattern={onPatternClick}
            onMove={holdFollowing}
          />
        )}
        <div {...lane}>
          {events.map((event, index) => {
            const classes = ['chord-block']
            if (event === current) classes.push('current')
            if (event.is_passing) classes.push('passing')
            if (committedUntil !== null && event.end_time > committedUntil) {
              classes.push('provisional')
            }
            if (isInLoop(event, loop)) classes.push('in-loop')
            const fix = fixOf(event, corrections)
            if (fix) classes.push('fixed')
            const label = labelOf(event)
            const was =
              fix &&
              chordSymbol(
                fix.original,
                rootNamesAt(keys, event.start_time)[fix.original.root_pitch_class],
              )
            return (
              <button
                {...item(index, was && `Fixed by you (was ${was})`)}
                type="button"
                key={event.start_time}
                className={classes.join(' ')}
                disabled={!onSelectChords}
                title={was && `Fixed by you (was ${was})`}
                onClick={(click) => onBlockClick(index, click)}
                style={{
                  left: event.start_time * PX_PER_SECOND,
                  width: (event.end_time - event.start_time) * PX_PER_SECOND,
                }}
              >
                <ChordName symbol={chordSymbol(event, label?.root_name)} numeral={label?.numeral} />
              </button>
            )
          })}
        </div>
        <KeyMarks keys={keys} pxPerSecond={PX_PER_SECOND} />
        <div className="playhead" style={{ left: playheadX }} />
      </div>
    </div>
  )
}
