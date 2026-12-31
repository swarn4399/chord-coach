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

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Timeline loop selection', () => {
  it('selects a clicked chord, and extends the range with shift-click', () => {
    const onSelectChords = vi.fn()
    render(<Timeline events={events} currentTime={0} loop={null} onSelectChords={onSelectChords} />)

    fireEvent.click(screen.getByRole('button', { name: 'F' }))
    fireEvent.click(screen.getByRole('button', { name: 'A' }), { shiftKey: true })

    expect(onSelectChords.mock.calls).toEqual([
      [1, 1],
      [1, 3],
    ])
  })

  it('a plain click starts a new range', () => {
    const onSelectChords = vi.fn()
    render(<Timeline events={events} currentTime={0} loop={null} onSelectChords={onSelectChords} />)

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

  it('is no Tab stop itself, unless its chords can’t be reached', () => {
    const { container, rerender } = render(
      <Timeline events={events} currentTime={0} loop={null} onSelectChords={() => {}} />,
    )
    const strip = container.querySelector('.timeline')
    expect(strip?.getAttribute('tabindex')).toBe('-1')
    rerender(<Timeline events={events} currentTime={0} loop={null} />)
    expect(strip?.getAttribute('tabindex')).toBeNull()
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

describe('Timeline following the playhead (ADR-0047)', () => {
  // 400 px visible = 5 s at 80 px/s; following keeps the playhead between 0 and 300 px in.
  const setUp = (loop: { start: number; end: number } | null = null) => {
    const now = vi.spyOn(Date, 'now').mockReturnValue(1000)
    const props = {
      events,
      loop,
      onSelectChords: () => {},
      sections: [{ label: 'A', start_time: 0, end_time: 8 }],
      onSelectSections: () => {},
    }
    const { container, rerender } = render(<Timeline {...props} currentTime={0} />)
    const strip = container.querySelector<HTMLDivElement>('.timeline')
    if (!strip) throw new Error('no timeline')
    Object.defineProperty(strip, 'clientWidth', { value: 400 })
    const playAt = (currentTime: number) =>
      rerender(<Timeline {...props} currentTime={currentTime} />)
    const scrollByHand = (scrollLeft: number) => {
      strip.scrollLeft = scrollLeft
      fireEvent.scroll(strip)
    }
    return { now, strip, playAt, scrollByHand }
  }

  it('stays where the user scrolled, then follows again 3 s later', () => {
    const { now, strip, playAt, scrollByHand } = setUp()
    playAt(4)
    expect(strip.scrollLeft).toBe(220)

    scrollByHand(0)
    playAt(4.5)
    expect(strip.scrollLeft).toBe(0)

    now.mockReturnValue(4001)
    playAt(4.6)
    expect(strip.scrollLeft).toBe(268)
  })

  it("doesn't count its own scrolling as the user's", () => {
    const { strip, playAt } = setUp()
    playAt(4)
    fireEvent.scroll(strip)
    playAt(4.9)
    playAt(5.8)
    playAt(6.6)
    expect(strip.scrollLeft).toBe(428)
  })

  it('follows again at once after a seek', () => {
    const { strip, playAt, scrollByHand } = setUp()
    playAt(4)
    scrollByHand(0)
    playAt(6)
    expect(strip.scrollLeft).toBe(380)
  })

  it('waits 3 s after an arrow key too, so the chord reached stays in view', () => {
    const { now, strip, playAt } = setUp()
    playAt(3)
    screen.getByRole('button', { name: 'C' }).focus()
    fireEvent.keyDown(screen.getByRole('button', { name: 'C' }), { key: 'ArrowRight' })
    playAt(3.9)
    expect(strip.scrollLeft).toBe(0)

    now.mockReturnValue(4001)
    playAt(4.1)
    expect(strip.scrollLeft).toBe(228)
  })

  it('stays put when the loop restarts', () => {
    const { strip, playAt, scrollByHand } = setUp({ start: 1, end: 4 })
    playAt(3.9)
    scrollByHand(1000)
    playAt(1)
    expect(strip.scrollLeft).toBe(1000)
  })

  it('follows again at once after a chord or section click', () => {
    const { strip, playAt, scrollByHand } = setUp()
    playAt(4)
    scrollByHand(1000)
    fireEvent.click(screen.getByRole('button', { name: 'F' }))
    playAt(4.5)
    expect(strip.scrollLeft).toBe(260)

    scrollByHand(1000)
    fireEvent.click(screen.getByRole('button', { name: 'Section A' }))
    playAt(5)
    expect(strip.scrollLeft).toBe(300)
  })
})

// Task 4.5: a fixed chord is marked (ADR-0054).
describe('Timeline fixes', () => {
  it('marks a fixed chord with what the model said', () => {
    const fix = {
      id: 'c1',
      analysis_id: 'a1',
      original: { ...events[1], root_pitch_class: 2, quality: 'min' },
      corrected: events[1],
      created_at: '2026-12-21T12:00:00Z',
    }
    render(<Timeline events={events} currentTime={0} loop={null} corrections={[fix]} />)

    const fixed = screen.getByRole('button', { name: 'F' })
    expect(fixed.className).toContain('fixed')
    expect(fixed.getAttribute('title')).toBe('Fixed by you (was Dm)')
    expect(screen.getByRole('button', { name: 'C' }).className).not.toContain('fixed')
  })
})

describe('Timeline numerals (ADR-0059)', () => {
  it('names each chord spelled for the key, with its numeral under it', () => {
    const flat = [chord(0, 2, 1), chord(2, 4, 0)]
    const labels = [
      { root_name: 'Db', numeral: '♭II' },
      { root_name: 'C', numeral: 'I' },
    ]
    const { container } = render(
      <Timeline
        events={flat}
        currentTime={0}
        loop={null}
        labelOf={(event) => labels[flat.indexOf(event)]}
      />,
    )

    expect(screen.getByRole('button', { name: 'Db ♭II' })).toBeTruthy()
    expect([...container.querySelectorAll('.numeral')].map((n) => n.textContent)).toEqual([
      '♭II',
      'I',
    ])
  })

  it('shows plain sharp names without labels, as on a live chart', () => {
    render(<Timeline events={[chord(0, 2, 1)]} currentTime={0} loop={null} />)

    expect(screen.getByRole('button', { name: 'C#' })).toBeTruthy()
  })
})
