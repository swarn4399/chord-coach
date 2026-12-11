import { useEffect, useRef } from 'react'

type PlayerProps = {
  src: string
  onTime: (seconds: number) => void
}

/**
 * The browser's audio player for the local file, reporting the playback position.
 *
 * While playing it reports every animation frame (~60/s): the audio element's own
 * `timeupdate` event fires only ~4 times a second, too coarse for chord changes.
 */
export function Player({ src, onTime }: PlayerProps) {
  const audioRef = useRef<HTMLAudioElement>(null)

  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return
    let frame = 0
    const report = () => onTime(audio.currentTime)
    const tick = () => {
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
    return () => {
      cancelAnimationFrame(frame)
      audio.removeEventListener('play', start)
      audio.removeEventListener('pause', stop)
      audio.removeEventListener('ended', stop)
      audio.removeEventListener('seeked', report)
    }
  }, [onTime])

  return <audio ref={audioRef} src={src} controls className="player" />
}
