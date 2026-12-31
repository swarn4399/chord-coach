import { useEffect, useRef } from 'react'

/**
 * For a panel that opens from a button (ADR-0067). Esc closes it, wherever the focus is.
 * However it closes, a focus that was inside goes back to where it was when it opened; one
 * that has moved on elsewhere stays there.
 */
export function useDismiss(onClose: () => void) {
  const latest = useRef(onClose)
  useEffect(() => {
    latest.current = onClose
  })
  useEffect(() => {
    const opener = document.activeElement
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') latest.current()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      // The panel is already gone, and its focus with it.
      if (document.activeElement === document.body && opener instanceof HTMLElement) {
        opener.focus({ preventScroll: true })
      }
    }
  }, [])
}
