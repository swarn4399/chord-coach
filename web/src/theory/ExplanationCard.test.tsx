// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { samplePattern } from '../api/generated-fixtures'
import { ExplanationCard } from './ExplanationCard'

const scrollIntoView = vi.fn()

beforeEach(() => {
  Element.prototype.scrollIntoView = scrollIntoView
})

afterEach(() => {
  cleanup()
  scrollIntoView.mockClear()
})

describe('ExplanationCard (ADR-0062)', () => {
  it('names the pattern, its key and numerals, with what to listen for before the why', () => {
    render(<ExplanationCard pattern={samplePattern} keyName="C major" onClose={() => {}} />)

    const card = screen.getByRole('region', { name: 'Explanation' })
    expect(screen.getByRole('heading', { name: 'ii–V–I in C major' })).toBeTruthy()
    expect(screen.getByText('ii V I')).toBeTruthy()
    const text = card.textContent ?? ''
    expect(text).toContain(`Listen for: ${samplePattern.listen_for}`)
    expect(text.indexOf('Listen for:')).toBeLessThan(text.indexOf(samplePattern.why_it_works))
  })

  it('scrolls into view when it opens, only as far as needed', () => {
    render(<ExplanationCard pattern={samplePattern} keyName="C major" onClose={() => {}} />)

    expect(scrollIntoView.mock.calls).toEqual([[{ block: 'nearest' }]])
  })

  it('closes', () => {
    const onClose = vi.fn()
    render(<ExplanationCard pattern={samplePattern} keyName="C major" onClose={onClose} />)

    fireEvent.click(screen.getByRole('button', { name: 'Close' }))

    expect(onClose).toHaveBeenCalledOnce()
  })
})
