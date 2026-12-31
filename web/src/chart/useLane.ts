import { useState, type FocusEvent, type KeyboardEvent } from 'react'
import { isInLoop, type Loop } from '../player/loop'
import { lastStartingAtOrBefore, spanAt } from './lookup'

type LaneOptions = {
  /** What screen readers call the strip. */
  label: string
  spans: readonly { start_time: number; end_time: number }[]
  currentTime: number
  loop: Loop | null
  /** The user moved along the strip; playback doesn't. */
  onMove: () => void
}

const buttonsIn = (lane: HTMLElement) => [...lane.querySelectorAll('button')]

/**
 * One strip of the timeline as a toolbar (ADR-0067): a single Tab stop, entered at the
 * item playing now, with the arrow keys, Home and End moving inside it. Spread `lane` on
 * the element around the strip's buttons and `item(index)` on each of them; it also tells
 * screen readers which one is playing and which are looped, after any `note`.
 */
export function useLane({ label, spans, currentTime, loop, onMove }: LaneOptions) {
  const [focused, setFocused] = useState<number | null>(null)
  const tabStop = focused ?? Math.max(lastStartingAtOrBefore(spans, currentTime), 0)
  const current = spanAt(spans, currentTime)

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return
    const buttons = buttonsIn(event.currentTarget)
    const from = buttons.indexOf(event.target as HTMLButtonElement)
    const targets: Partial<Record<string, number>> = {
      ArrowLeft: Math.max(from - 1, 0),
      ArrowRight: Math.min(from + 1, buttons.length - 1),
      Home: 0,
      End: buttons.length - 1,
    }
    const to = targets[event.key]
    if (to === undefined) return
    event.preventDefault()
    buttons[to].focus()
    onMove()
  }
  const onFocus = (event: FocusEvent<HTMLElement>) =>
    setFocused(buttonsIn(event.currentTarget).indexOf(event.target as HTMLButtonElement))
  const onBlur = () => setFocused(null)

  const item = (index: number, note?: string | false) => {
    const notes = [note, isInLoop(spans[index], loop) && 'in the loop'].filter(Boolean)
    return {
      tabIndex: index === tabStop ? 0 : -1,
      'aria-current': spans[index] === current || undefined,
      'aria-description': notes.join(', ') || undefined,
    }
  }
  return { lane: { role: 'toolbar', 'aria-label': label, onKeyDown, onFocus, onBlur }, item }
}
