import { useState } from 'react'

const STORAGE_KEY = 'chord-coach.theory'

/** Whether theory is shown: off at first, then as last set in this browser (ADR-0062). */
export function useTheory(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(() => localStorage.getItem(STORAGE_KEY) === 'on')
  const change = (next: boolean) => {
    localStorage.setItem(STORAGE_KEY, next ? 'on' : 'off')
    setOn(next)
  }
  return [on, change]
}
