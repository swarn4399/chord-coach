import { useEffect, useRef } from 'react'
import type { ChordEvent } from '../api/generated-types'
import { chordAt } from './lookup'
import { chordSymbol } from './symbol'

const PX_PER_SECOND = 80

type TimelineProps = {
  events: readonly ChordEvent[]
  currentTime: number
}

/**
 * The chord chart as a horizontal strip: one block per chord, as wide as it lasts, with
 * a playhead. The current chord is highlighted and passing chords are dimmed. When the
 * playhead leaves the visible part, the strip scrolls to put it a quarter of the way in.
 */
export function Timeline({ events, currentTime }: TimelineProps) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const current = chordAt(events, currentTime)
  const playheadX = currentTime * PX_PER_SECOND
  const width = (events.at(-1)?.end_time ?? 0) * PX_PER_SECOND

  useEffect(() => {
    const strip = scrollRef.current
    if (!strip) return
    const visibleWidth = strip.clientWidth
    if (playheadX < strip.scrollLeft || playheadX > strip.scrollLeft + visibleWidth * 0.75) {
      strip.scrollLeft = playheadX - visibleWidth * 0.25
    }
  }, [playheadX])

  return (
    <div className="timeline" ref={scrollRef}>
      <div className="timeline-track" style={{ width }}>
        {events.map((event) => {
          const classes = ['chord-block']
          if (event === current) classes.push('current')
          if (event.is_passing) classes.push('passing')
          return (
            <div
              key={event.start_time}
              className={classes.join(' ')}
              style={{
                left: event.start_time * PX_PER_SECOND,
                width: (event.end_time - event.start_time) * PX_PER_SECOND,
              }}
            >
              {chordSymbol(event)}
            </div>
          )
        })}
        <div className="playhead" style={{ left: playheadX }} />
      </div>
    </div>
  )
}
