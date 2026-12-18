// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChordEvent } from '../api/generated-types'
import { Timeline } from './Timeline'

// Task 2.4's gate (with LoopControls.test.tsx): picking a chord range as the loop.
const chord = (start_time: number, end_time: number, root_pitch_class: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class,
  quality: 'maj',
})

// C 0-2 | F 2-4 | G 4-6 | A 6-8
const events = [chord(0, 2, 0), chord(2, 4, 5), chord(4, 6, 7), chord(6, 8, 9)]

afterEach(cleanup)

describe('Timeline loop selection', () => {
  it('selects a clicked chord, and extends the range with shift-click', () => {
    const onSelectChords = vi.fn()
    render(
      <Timeline events={events} currentTime={0} loop={null} onSelectChords={onSelectChords} />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'F' }))
    fireEvent.click(screen.getByRole('button', { name: 'A' }), { shiftKey: true })

    expect(onSelectChords.mock.calls).toEqual([
      [1, 1],
      [1, 3],
    ])
  })

  it('a plain click starts a new range', () => {
    const onSelectChords = vi.fn()
    render(
      <Timeline events={events} currentTime={0} loop={null} onSelectChords={onSelectChords} />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'F' }))
    fireEvent.click(screen.getByRole('button', { name: 'G' }))

    expect(onSelectChords).toHaveBeenLastCalledWith(2, 2)
  })

  it('marks the chords inside the loop', () => {
    render(
      <Timeline
        events={events}
        currentTime={0}
        loop={{ start: 2, end: 6 }}
        onSelectChords={() => {}}
      />,
    )

    const inLoop = screen
      .getAllByRole('button')
      .filter((block) => block.classList.contains('in-loop'))
      .map((block) => block.textContent)
    expect(inLoop).toEqual(['F', 'G'])
  })
})

describe('Timeline while recording', () => {
  it('dashes only the chords ending after the commit line', () => {
    render(<Timeline events={events} currentTime={8} loop={null} committedUntil={4} />)

    const provisional = screen
      .getAllByRole('button')
      .filter((block) => block.classList.contains('provisional'))
      .map((block) => block.textContent)
    expect(provisional).toEqual(['G', 'A'])
  })

  it("can't be clicked without a loop to pick", () => {
    render(<Timeline events={events} currentTime={8} loop={null} committedUntil={4} />)

    expect(
      screen.getAllByRole('button').every((block) => (block as HTMLButtonElement).disabled),
    ).toBe(true)
  })
})

describe('Timeline sections (ADR-0046)', () => {
  const sections = [
    { label: 'A', start_time: 0, end_time: 4 },
    { label: 'B', start_time: 4, end_time: 8 },
  ]

  it('draws the section lane above the chords when there are sections', () => {
    const onSelectSections = vi.fn()
    const { container } = render(
      <Timeline
        events={events}
        currentTime={0}
        loop={null}
        onSelectChords={() => {}}
        sections={sections}
        onSelectSections={onSelectSections}
      />,
    )

    expect(container.querySelector('.timeline-track.has-sections')).not.toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Section B' }))
    expect(onSelectSections).toHaveBeenCalledWith(1, 1)
  })

  it('has no lane without sections', () => {
    const { container } = render(
      <Timeline
        events={events}
        currentTime={0}
        loop={null}
        onSelectChords={() => {}}
        sections={[]}
        onSelectSections={() => {}}
      />,
    )

    expect(container.querySelector('.section-block')).toBeNull()
    expect(container.querySelector('.has-sections')).toBeNull()
  })
})
