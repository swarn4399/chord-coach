import type { ChordEvent } from '../api/generated-types'
import { lookAhead } from './upcoming'
import { chordSymbol } from './symbol'

type LookAheadProps = {
  events: readonly ChordEvent[]
  currentTime: number
  /** Playback speed: the countdown is in real seconds, so it is song seconds / speed. */
  playbackRate: number
}

/** The chord now (large), the next three, and a countdown to the next change. */
export function LookAhead({ events, currentTime, playbackRate }: LookAheadProps) {
  const { current, upcoming, secondsToNext } = lookAhead(events, currentTime)
  const next = upcoming[0]
  return (
    <section className="lookahead">
      <div className="now" aria-label="Now playing">
        {current ? chordSymbol(current) : '—'}
      </div>
      <ol className="upcoming" aria-label="Up next">
        {upcoming.map((event) => (
          <li key={event.start_time} className={event.is_passing ? 'passing' : undefined}>
            {chordSymbol(event)}
          </li>
        ))}
      </ol>
      {next && secondsToNext !== null && (
        <p className="countdown" aria-label="Countdown">
          {chordSymbol(next)} in {(secondsToNext / playbackRate).toFixed(1)} s
        </p>
      )}
    </section>
  )
}
