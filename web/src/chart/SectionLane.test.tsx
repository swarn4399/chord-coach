// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Section } from '../api/generated-types'
import { SectionLane } from './SectionLane'

// Task 3.4b's gate (ADR-0046): the section lane above the chord blocks.
const section = (label: string, start_time: number, end_time: number): Section => ({
  label,
  start_time,
  end_time,
})

// A 0-10 | A 10-20 | B 20-28 | A 28-38
const sections = [
  section('A', 0, 10),
  section('A', 10, 20),
  section('B', 20, 28),
  section('A', 28, 38),
]

const renderLane = (props: Partial<Parameters<typeof SectionLane>[0]> = {}) =>
  render(
    <SectionLane
      sections={sections}
      currentTime={0}
      loop={null}
      pxPerSecond={10}
      onSelectSections={() => {}}
      onMove={() => {}}
      {...props}
    />,
  )

const bars = () => screen.getAllByRole('button')

afterEach(cleanup)

describe('SectionLane', () => {
  it('draws one lettered bar per section, on the timeline scale', () => {
    renderLane()

    expect(bars().map((bar) => bar.textContent)).toEqual(['A', 'A', 'B', 'A'])
    expect(bars()[2].style.left).toBe('200px')
    expect(bars()[2].style.width).toBe('80px')
  })

  it('gives each letter its own colour, the same for every repeat', () => {
    renderLane()

    const colours = bars().map((bar) =>
      [...bar.classList].find((name) => name.startsWith('section-colour-')),
    )
    expect(colours).toEqual([
      'section-colour-0',
      'section-colour-0',
      'section-colour-1',
      'section-colour-0',
    ])
  })

  it('marks the section under the playhead', () => {
    renderLane({ currentTime: 22 })

    const current = bars().map((bar) => bar.classList.contains('current'))
    expect(current).toEqual([false, false, true, false])
  })

  it('marks the sections inside the loop', () => {
    renderLane({ loop: { start: 10, end: 28 } })

    const inLoop = bars().map((bar) => bar.classList.contains('in-loop'))
    expect(inLoop).toEqual([false, true, true, false])
  })

  it('selects a clicked section, and extends the range with shift-click either way', () => {
    const onSelectSections = vi.fn()
    renderLane({ onSelectSections })

    fireEvent.click(bars()[2])
    fireEvent.click(bars()[0], { shiftKey: true })
    fireEvent.click(bars()[3])

    expect(onSelectSections.mock.calls).toEqual([
      [2, 2],
      [2, 0],
      [3, 3],
    ])
  })
})
