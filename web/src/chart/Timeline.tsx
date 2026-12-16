import { useEffect, useRef, type MouseEvent } from 'react'
import type { ChordEvent } from '../api/generated-types'
import type { Loop } from '../player/loop'
import { chordAt } from './lookup'
import { chordSymbol } from './symbol'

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
}

/**
 * The chord chart as a horizontal strip: one block per chord, as wide as it lasts, with
 * a playhead. The current chord is highlighted, passing chords are dimmed and chords inside
 * the loop are marked. When the playhead leaves the visible part, the strip scrolls to put
 * it a quarter of the way in.
 */
export function Timeline({
  events,
  currentTime,
  loop,
  committedUntil = null,
  onSelectChords,
}: TimelineProps) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const anchorRef = useRef<number | null>(null)
  const current = chordAt(events, currentTime)
  const playheadX = currentTime * PX_PER_SECOND
  // While recording, the playhead runs ahead of the last chord analysed.
  const width = Math.max(events.at(-1)?.end_time ?? 0, currentTime) * PX_PER_SECOND

  useEffect(() => {
    const strip = scrollRef.current
    if (!strip) return
    const visibleWidth = strip.clientWidth
    if (playheadX < strip.scrollLeft || playheadX > strip.scrollLeft + visibleWidth * 0.75) {
      strip.scrollLeft = playheadX - visibleWidth * 0.25
    }
  }, [playheadX])

  const onBlockClick = (index: number, click: MouseEvent) => {
    const anchor = click.shiftKey && anchorRef.current !== null ? anchorRef.current : index
    anchorRef.current = anchor
    onSelectChords?.(anchor, index)
  }

  return (
    <div className="timeline" ref={scrollRef}>
      <div className="timeline-track" style={{ width }}>
        {events.map((event, index) => {
          const classes = ['chord-block']
          if (event === current) classes.push('current')
          if (event.is_passing) classes.push('passing')
          if (committedUntil !== null && event.end_time > committedUntil) {
            classes.push('provisional')
          }
          if (loop && event.start_time >= loop.start && event.end_time <= loop.end) {
            classes.push('in-loop')
          }
          return (
            <button
              type="button"
              key={event.start_time}
              className={classes.join(' ')}
              disabled={!onSelectChords}
              onClick={(click) => onBlockClick(index, click)}
              style={{
                left: event.start_time * PX_PER_SECOND,
                width: (event.end_time - event.start_time) * PX_PER_SECOND,
              }}
            >
              {chordSymbol(event)}
            </button>
          )
        })}
        <div className="playhead" style={{ left: playheadX }} />
      </div>
    </div>
  )
}
