import { useEffect, useRef } from 'react'
import type { Pattern } from '../api/generated-types'
import { useDismiss } from '../chart/useDismiss'
import { patternTitle } from './patternTitle'

type ExplanationCardProps = {
  pattern: Pattern
  /** The key it is in, such as "C major". */
  keyName: string
  onClose: () => void
}

/**
 * Why the looped pattern works (ADR-0062). What to listen for comes first: the pattern may
 * already be playing. The page scrolls just enough to show the card when it opens.
 */
export function ExplanationCard({ pattern, keyName, onClose }: ExplanationCardProps) {
  useDismiss(onClose)
  const cardRef = useRef<HTMLElement>(null)
  useEffect(() => {
    cardRef.current?.scrollIntoView({ block: 'nearest' })
  }, [])
  return (
    <section className="explanation-card" aria-label="Explanation" ref={cardRef}>
      <div className="explanation-header">
        <h3>
          {patternTitle(pattern)} in {keyName}
        </h3>
        <span className="explanation-numerals">{pattern.numerals.join(' ')}</span>
        <button type="button" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        <strong>Listen for:</strong> {pattern.listen_for}
      </p>
      <h4>Why it works</h4>
      <p>{pattern.why_it_works}</p>
    </section>
  )
}
