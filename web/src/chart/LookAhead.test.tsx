// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { ChordEvent, ChordLabel, KeyStretch } from '../api/generated-types'
import { LookAhead } from './LookAhead'

// Task 2.3's gate: component tests for the look-ahead view.
const chord = (
  start_time: number,
  end_time: number,
  root_pitch_class: number,
  quality: string,
  is_passing = false,
): ChordEvent => ({ start_time, end_time, root_pitch_class, quality, is_passing })

// C 0-2 | G 2-2.5 (passing) | Am7 2.5-4 | gap | F 5-7
const events = [
  chord(0, 2, 0, 'maj'),
  chord(2, 2.5, 7, 'maj', true),
  chord(2.5, 4, 9, 'min7'),
  chord(5, 7, 5, 'maj'),
]

const upcomingTexts = () =>
  within(screen.getByRole('list', { name: 'Up next' }))
    .queryAllByRole('listitem')
    .map((item) => item.textContent)

afterEach(cleanup)

describe('LookAhead', () => {
  it('shows the current chord, the next three and a countdown', () => {
    render(<LookAhead events={events} currentTime={0.6} playbackRate={1} />)

    expect(screen.getByLabelText('Now playing').textContent).toBe('C')
    expect(upcomingTexts()).toEqual(['G', 'Am7', 'F'])
    expect(screen.getByLabelText('Countdown').textContent).toBe('G in 1.4 s')
  })

  it('dims a passing chord in the upcoming list', () => {
    render(<LookAhead events={events} currentTime={0.6} playbackRate={1} />)

    const [passing, stable] = within(screen.getByRole('list', { name: 'Up next' })).getAllByRole(
      'listitem',
    )
    expect(passing.className).toBe('passing')
    expect(stable.className).toBe('')
  })

  it('shows a dash in a gap and counts down to the next chord', () => {
    render(<LookAhead events={events} currentTime={4.5} playbackRate={1} />)

    expect(screen.getByLabelText('Now playing').textContent).toBe('—')
    expect(upcomingTexts()).toEqual(['F'])
    expect(screen.getByLabelText('Countdown').textContent).toBe('F in 0.5 s')
  })

  it('counts down in real seconds when slowed down', () => {
    render(<LookAhead events={events} currentTime={0.6} playbackRate={0.5} />)

    expect(screen.getByLabelText('Countdown').textContent).toBe('G in 2.8 s')
  })

  it('hides the countdown after the last change', () => {
    render(<LookAhead events={events} currentTime={6} playbackRate={1} />)

    expect(screen.getByLabelText('Now playing').textContent).toBe('F')
    expect(upcomingTexts()).toEqual([])
    expect(screen.queryByLabelText('Countdown')).toBeNull()
  })
})

describe('LookAhead numerals (ADR-0059)', () => {
  const FLATS: KeyStretch['root_names'] = [
    'C',
    'Db',
    'D',
    'Eb',
    'E',
    'F',
    'Gb',
    'G',
    'Ab',
    'A',
    'Bb',
    'B',
  ]
  // C major 0-4.5 | F major 4.5-7: the key changes before the F.
  const keys: KeyStretch[] = [
    {
      start_time: 0,
      end_time: 4.5,
      key: { tonic_pitch_class: 0, mode: 'major' },
      root_names: FLATS,
    },
    {
      start_time: 4.5,
      end_time: 7,
      key: { tonic_pitch_class: 5, mode: 'major' },
      root_names: FLATS,
    },
  ]
  const labels: ChordLabel[] = [
    { root_name: 'C', numeral: 'I' },
    { root_name: 'G', numeral: 'V' },
    { root_name: 'A', numeral: 'vi7' },
    { root_name: 'F', numeral: 'I' },
  ]
  const labelOf = (event: ChordEvent) => labels[events.indexOf(event)]

  it('shows each chord’s numeral, and marks the key change before the first chord in it', () => {
    render(
      <LookAhead
        events={events}
        currentTime={0.6}
        playbackRate={1}
        labelOf={labelOf}
        keys={keys}
      />,
    )

    expect(screen.getByLabelText('Now playing').textContent).toBe('C I')
    expect(upcomingTexts()).toEqual(['G V', 'Am7 vi7', '→ F major', 'F I'])
  })

  it('marks no change for chords in the key already playing', () => {
    render(
      <LookAhead
        events={events}
        currentTime={5.5}
        playbackRate={1}
        labelOf={labelOf}
        keys={keys}
      />,
    )

    expect(screen.getByLabelText('Now playing').textContent).toBe('F I')
    expect(upcomingTexts()).toEqual([])
  })

  it('spells the root for the key', () => {
    const flat = [chord(0, 2, 10, 'maj')]
    render(
      <LookAhead
        events={flat}
        currentTime={0}
        playbackRate={1}
        labelOf={() => ({ root_name: 'Bb', numeral: '♭VII' })}
      />,
    )

    expect(screen.getByLabelText('Now playing').textContent).toBe('Bb ♭VII')
  })
})
