import { useEffect, type RefObject } from 'react'

const LANE_KEYS = ['ArrowLeft', 'ArrowRight', 'Home', 'End']

/** Text boxes type a space, and the browser's player already plays and pauses on it. */
const KEEPS_SPACE = 'input:not([type="file"]), audio'
const PRESSED_BY_SPACE = 'button, summary, input[type="file"]'

/**
 * Space plays and pauses (ADR-0067), except on a control the user reached by keyboard,
 * which it presses as usual. One they clicked keeps the focus too, but there Space means
 * the music: after a click on Set A it must not press Set A again.
 */
export function useSpaceBar(audioRef: RefObject<HTMLAudioElement | null>) {
  useEffect(() => {
    let byKeyboard = false
    const onPointerDown = () => {
      byKeyboard = false
    }
    const isOurs = (event: KeyboardEvent) => {
      if (event.key !== ' ' || event.ctrlKey || event.altKey || event.metaKey) return false
      const target = event.target as Element
      return !target.matches(KEEPS_SPACE) && !(byKeyboard && target.matches(PRESSED_BY_SPACE))
    }
    const onKeyDown = (event: KeyboardEvent) => {
      // A timeline strip prevents the default of the keys it moves on (useLane).
      if (event.key === 'Tab' || (LANE_KEYS.includes(event.key) && event.defaultPrevented)) {
        byKeyboard = true
      }
      const audio = audioRef.current
      if (!audio || !isOurs(event)) return
      event.preventDefault()
      if (event.repeat) return
      if (audio.paused) void audio.play()
      else audio.pause()
    }
    // Space presses a button as it comes up, which a prevented keydown may not stop.
    const onKeyUp = (event: KeyboardEvent) => {
      if (isOurs(event)) event.preventDefault()
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    document.addEventListener('keyup', onKeyUp)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
      document.removeEventListener('keyup', onKeyUp)
    }
  }, [audioRef])
}
