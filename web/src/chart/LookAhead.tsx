import { Fragment } from 'react'
import type { ChordEvent, ChordLabel, KeyStretch } from '../api/generated-types'
import { ChordName } from './ChordName'
import { lastStartingAtOrBefore } from './lookup'
import { chordSymbol, keyName } from './symbol'
import { lookAhead } from './upcoming'

type LookAheadProps = {
  events: readonly ChordEvent[]
  currentTime: number
  /** Playback speed: the countdown is in real seconds, so it is song seconds / speed. */
  playbackRate: number
  /** A chord's spelled root and numeral (ADR-0059); undefined without keys. */
  labelOf?: (event: ChordEvent) => ChordLabel | undefined
  keys?: readonly KeyStretch[]
}

/**
 * The chord now (large), the next three, and a countdown to the next change. Each chord
 * shows its numeral; the first chord in a new key comes after a "→ D major" mark, so
 * every numeral in view has its key (ADR-0059).
 */
export function LookAhead({
  events,
  currentTime,
  playbackRate,
  labelOf = () => undefined,
  keys = [],
}: LookAheadProps) {
  const { current, upcoming, secondsToNext } = lookAhead(events, currentTime)
  const next = upcoming[0]
  // Before the first stretch counts as in it: the header already names that key.
  const stretchAt = (t: number) => Math.max(lastStartingAtOrBefore(keys, t), 0)
  const symbol = (event: ChordEvent) => chordSymbol(event, labelOf(event)?.root_name)
  return (
    <section className="lookahead">
      <div className="now" aria-label="Now playing">
        {current ? <ChordName symbol={symbol(current)} numeral={labelOf(current)?.numeral} /> : '—'}
      </div>
      <ol className="upcoming" aria-label="Up next">
        {upcoming.map((event, index) => {
          const before = index === 0 ? currentTime : upcoming[index - 1].start_time
          const stretch = stretchAt(event.start_time)
          const newKey = keys.length > 0 && stretch !== stretchAt(before)
          return (
            <Fragment key={event.start_time}>
              {newKey && <li className="key-change">→ {keyName(keys[stretch])}</li>}
              <li className={event.is_passing ? 'passing' : undefined}>
                <ChordName symbol={symbol(event)} numeral={labelOf(event)?.numeral} />
              </li>
            </Fragment>
          )
        })}
      </ol>
      {next && secondsToNext !== null && (
        <p className="countdown" aria-label="Countdown">
          {symbol(next)} in {(secondsToNext / playbackRate).toFixed(1)} s
        </p>
      )}
    </section>
  )
}
