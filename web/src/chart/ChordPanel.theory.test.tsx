// @vitest-environment jsdom
// Task 5.5: the Theory switch, the pattern lane and the explanation card (ADR-0062).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { samplePattern } from '../api/generated-fixtures'
import type { ChordEvent, ChordLabel, KeyStretch, Pattern } from '../api/generated-types'
import type { Loop } from '../player/loop'
import { ChordPanel } from './ChordPanel'

const chord = (start_time: number, root_pitch_class: number, quality: string): ChordEvent => ({
  start_time,
  end_time: start_time + 2,
  root_pitch_class,
  quality,
})

// Dm G C | F G C, the second in time for another pattern
const events = [
  chord(0, 2, 'min'),
  chord(2, 7, 'maj'),
  chord(4, 0, 'maj'),
  chord(6, 5, 'maj'),
  chord(8, 7, 'maj'),
  chord(10, 0, 'maj'),
]
const labels: ChordLabel[] = [
  { root_name: 'D', numeral: 'ii' },
  { root_name: 'G', numeral: 'V' },
  { root_name: 'C', numeral: 'I' },
  { root_name: 'F', numeral: 'IV' },
  { root_name: 'G', numeral: 'V' },
  { root_name: 'C', numeral: 'I' },
]
const keys: KeyStretch[] = [
  {
    start_time: 0,
    end_time: 12,
    key: { tonic_pitch_class: 0, mode: 'major' },
    root_names: ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B'],
  },
]
const patterns: Pattern[] = [
  { ...samplePattern, start_time: 0, end_time: 6 },
  { ...samplePattern, name: 'IV-V-I', numerals: ['IV', 'V', 'I'], start_time: 6, end_time: 12 },
]

/** The panel with the loop kept as the app keeps it, and shown for the tests to read. */
function Song({
  playable = true,
  songKeys = keys,
  songPatterns = patterns,
}: {
  playable?: boolean
  songKeys?: KeyStretch[]
  songPatterns?: Pattern[]
}) {
  const [loop, setLoop] = useState<Loop | null>(null)
  return (
    <>
      <output>{loop ? `${loop.start}-${loop.end}` : 'none'}</output>
      <ChordPanel
        events={events}
        sections={[]}
        keys={songKeys}
        labels={labels}
        patterns={songPatterns}
        committedUntil={null}
        currentTime={0}
        view="simple"
        onViewChange={() => {}}
        practice={
          playable
            ? { loop, onLoopChange: setLoop, onLoopPicked: setLoop, playbackRate: 1 }
            : null
        }
      />
    </>
  )
}

const theorySwitch = () => screen.getByRole('button', { name: 'Theory' })
const mark = (name: string) => screen.getByRole('button', { name })
const card = () => screen.queryByRole('region', { name: 'Explanation' })
const loopShown = () => screen.getByText(/^(none|\d+-\d+)$/).textContent

beforeEach(() => {
  localStorage.clear()
  Element.prototype.scrollIntoView = () => {}
})
afterEach(cleanup)

describe('the Theory switch', () => {
  it('is off at first: chord names and the key, but no numerals or patterns', () => {
    const { container } = render(<Song />)

    expect(theorySwitch().getAttribute('aria-pressed')).toBe('false')
    expect(screen.getByText('Key: C major')).toBeTruthy()
    expect(mark('Dm')).toBeTruthy()
    expect(container.querySelector('.numeral')).toBeNull()
    expect(screen.queryByRole('button', { name: 'ii–V–I' })).toBeNull()
  })

  it('shows the numerals and the pattern lane when on', () => {
    render(<Song />)

    fireEvent.click(theorySwitch())

    expect(theorySwitch().getAttribute('aria-pressed')).toBe('true')
    expect(mark('Dm ii')).toBeTruthy()
    expect(mark('ii–V–I')).toBeTruthy()
  })

  it('is remembered the next time the page opens', () => {
    render(<Song />)
    fireEvent.click(theorySwitch())
    cleanup()

    render(<Song />)
    expect(theorySwitch().getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(theorySwitch())
    cleanup()

    render(<Song />)
    expect(theorySwitch().getAttribute('aria-pressed')).toBe('false')
  })

  it('is not offered without keys, as while recording', () => {
    render(<Song songKeys={[]} songPatterns={[]} />)

    expect(screen.queryByRole('button', { name: 'Theory' })).toBeNull()
  })
})

describe('explaining a pattern', () => {
  const openCard = () => {
    const view = render(<Song />)
    fireEvent.click(theorySwitch())
    fireEvent.click(mark('ii–V–I'))
    return view
  }

  it('loops a clicked pattern and explains it', () => {
    openCard()

    expect(loopShown()).toBe('0-6')
    expect(screen.getByRole('heading', { name: 'ii–V–I in C major' })).toBeTruthy()
  })

  it('changes to another pattern clicked', () => {
    openCard()

    fireEvent.click(mark('IV–V–I'))

    expect(loopShown()).toBe('6-12')
    expect(screen.getByRole('heading', { name: 'IV–V–I in C major' })).toBeTruthy()
  })

  it('closes with Close or by turning Theory off, and the loop stays', () => {
    openCard()
    fireEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(card()).toBeNull()
    expect(loopShown()).toBe('0-6')

    fireEvent.click(mark('ii–V–I'))
    expect(card()).not.toBeNull()
    fireEvent.click(theorySwitch())
    expect(card()).toBeNull()
    expect(loopShown()).toBe('0-6')

    fireEvent.click(theorySwitch())
    expect(card()).toBeNull()
  })

  it.each(['Clear loop', 'F IV'])('closes on "%s", which changes the loop', (name) => {
    openCard()

    fireEvent.click(mark(name))

    expect(card()).toBeNull()
  })

  it('closes with Esc, back on the pattern, but not taking focus from elsewhere', () => {
    render(<Song />)
    fireEvent.click(theorySwitch())
    const pattern = mark('ii–V–I')
    pattern.focus()
    fireEvent.click(pattern)
    screen.getByRole('button', { name: 'Close' }).focus()
    fireEvent.keyDown(screen.getByRole('button', { name: 'Close' }), { key: 'Escape' })
    expect(card()).toBeNull()
    expect(document.activeElement).toBe(pattern)

    fireEvent.click(pattern)
    const chord = mark('F IV')
    chord.focus()
    fireEvent.click(chord)
    expect(card()).toBeNull()
    expect(document.activeElement).toBe(chord)
  })

  it('closes when a fix leaves no such pattern', () => {
    const { rerender } = openCard()

    rerender(<Song songPatterns={[patterns[1]]} />)

    expect(card()).toBeNull()
  })

  it('has no lane for a song that cannot be played', () => {
    render(<Song playable={false} />)
    fireEvent.click(theorySwitch())

    expect(mark('Dm ii')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'ii–V–I' })).toBeNull()
  })
})
