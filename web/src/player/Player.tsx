import { useEffect, useRef } from 'react'
import { loopRestart, type Loop } from './loop'
import { useSpaceBar } from './useSpaceBar'

type PlayerProps = {
  src: string
  onTime: (seconds: number) => void
  loop: Loop | null
  playbackRate: number
  /** Jump here once each time a new request arrives; playing or paused stays as it was. */
  seekTo: { time: number } | null
}

/**
 * How far past a chord's start a jump lands. Browsers drop fractions of a microsecond, so
 * aiming at the start itself lands just before it, and the page shows the chord before.
 */
const LANDING_SECONDS = 0.001

/**
 * The browser's audio player for the local file, reporting the playback position.
 *
 * While playing it reports every animation frame (~60/s): the audio element's own
 * `timeupdate` event fires only ~4 times a second, too coarse for chord changes. On the
 * first frame at or past the loop end, playback jumps back to the loop start.
 *
 * The speed is also set as the default rate, since loading a new file resets the rate to
 * the default. Pitch correction stays on, so slowed audio keeps its key.
 *
 * Space plays and pauses from anywhere on the page (ADR-0067).
 *
 * A `seekTo` request moves the playhead, e.g. to a loop picked on the timeline (ADR-0046).
 */
export function Player({ src, onTime, loop, playbackRate, seekTo }: PlayerProps) {
  const audioRef = useRef<HTMLAudioElement>(null)
  useSpaceBar(audioRef)

  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return
    audio.preservesPitch = true
    audio.defaultPlaybackRate = playbackRate
    audio.playbackRate = playbackRate
  }, [playbackRate, src])

  useEffect(() => {
    const audio = audioRef.current
    if (audio && seekTo) audio.currentTime = seekTo.time + LANDING_SECONDS
  }, [seekTo])

  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return
    let frame = 0
    const report = () => onTime(audio.currentTime)
    const tick = () => {
      const restart = loopRestart(loop, audio.currentTime)
      if (restart !== null) audio.currentTime = restart + LANDING_SECONDS
      report()
      frame = requestAnimationFrame(tick)
    }
    const start = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(tick)
    }
    const stop = () => {
      cancelAnimationFrame(frame)
      report()
    }
    audio.addEventListener('play', start)
    audio.addEventListener('pause', stop)
    audio.addEventListener('ended', stop)
    audio.addEventListener('seeked', report)
    // A loop picked mid-playback re-runs this effect without a new 'play' event.
    if (!audio.paused) start()
    return () => {
      cancelAnimationFrame(frame)
      audio.removeEventListener('play', start)
      audio.removeEventListener('pause', stop)
      audio.removeEventListener('ended', stop)
      audio.removeEventListener('seeked', report)
    }
  }, [onTime, loop])

  return <audio ref={audioRef} src={src} controls className="player" />
}
