// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChordEvent, KeyStretch, Section } from '../api/generated-types'
import { ChordPanel, type Practice } from './ChordPanel'

const chord = (start_time: number, end_time: number, root_pitch_class: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class,
  quality: 'maj',
})

// C 0-2 | F 2-4
const events = [chord(0, 2, 0), chord(2, 4, 5)]
// A 0-2 | B 2-4
const sections: Section[] = [
  { label: 'A', start_time: 0, end_time: 2 },
  { label: 'B', start_time: 2, end_time: 4 },
]
const practice: Practice = {
  loop: null,
  onLoopChange: () => {},
  onLoopPicked: () => {},
  playbackRate: 1,
}

const renderPanel = (
  overrides: Partial<{
    events: ChordEvent[]
    sections: Section[]
    keys: KeyStretch[]
    currentTime: number
    committedUntil: number | null
    practice: Practice | null
  }>,
) =>
  render(
    <ChordPanel
      events={events}
      sections={[]}
      committedUntil={null}
      currentTime={0}
      view="simple"
      onViewChange={() => {}}
      practice={practice}
      {...overrides}
    />,
  )

afterEach(cleanup)

// A minor 1-3 | C major 3-4
const A_MINOR_NAMES: KeyStretch['root_names'] = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
const keys: KeyStretch[] = [
  {
    start_time: 1,
    end_time: 3,
    key: { tonic_pitch_class: 9, mode: 'minor' },
    root_names: A_MINOR_NAMES,
  },
  {
    start_time: 3,
    end_time: 4,
    key: { tonic_pitch_class: 0, mode: 'major' },
    root_names: A_MINOR_NAMES,
  },
]

describe('ChordPanel keys (ADR-0057)', () => {
  it.each([
    [2, 'Key: A minor'],
    [3, 'Key: C major'],
    [0, 'Key: A minor'], // before the first stretch: the first
    [5, 'Key: C major'], // after the last: the last
  ])('at %s s shows "%s" beside the view toggle', (currentTime, text) => {
    renderPanel({ keys, currentTime })

    expect(screen.getByText(text)).toBeTruthy()
  })

  it('marks each key change on the timeline', () => {
    renderPanel({ keys })

    expect(screen.getByText('→ C major')).toBeTruthy()
  })

  it('shows no key when there is none', () => {
    const { container } = renderPanel({ keys: [] })

    expect(container.querySelector('.song-key')).toBeNull()
  })
})

describe('ChordPanel while recording', () => {
  it('shows the view toggle and the timeline, but no look-ahead or loop buttons', () => {
    const { container } = renderPanel({ committedUntil: 0, practice: null })

    expect(screen.getByRole('group', { name: 'Chord view' })).toBeTruthy()
    expect(container.querySelector('.timeline')).not.toBeNull()
    expect(screen.queryByLabelText('Now playing')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Set A' })).toBeNull()
    expect(screen.getByText('Dashed chords may still change.')).toBeTruthy()
  })

  it('says the first chords are coming until there are some', () => {
    renderPanel({ events: [], committedUntil: 0, practice: null })
    expect(screen.getByText('First chords in a few seconds…')).toBeTruthy()

    cleanup()
    renderPanel({ committedUntil: 0, practice: null })
    expect(screen.queryByText('First chords in a few seconds…')).toBeNull()
  })
})

describe('ChordPanel for a saved song opened without its file (ADR-0052)', () => {
  it('shows the view toggle and the timeline, with no recording notes', () => {
    const { container } = renderPanel({ practice: null })

    expect(screen.getByRole('group', { name: 'Chord view' })).toBeTruthy()
    expect(container.querySelector('.timeline')).not.toBeNull()
    expect(screen.queryByLabelText('Now playing')).toBeNull()
    expect(screen.queryByText('Dashed chords may still change.')).toBeNull()
  })
})

describe('ChordPanel for a song', () => {
  it('has the look-ahead and loop buttons, and no recording notes', () => {
    renderPanel({})

    expect(screen.getByLabelText('Now playing')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Set A' })).toBeTruthy()
    expect(screen.queryByText(/Dashed chords/)).toBeNull()
  })

  it('notes dashed chords kept from a failed recording, only if there are any', () => {
    renderPanel({ committedUntil: 2 })
    expect(
      screen.getByText("Dashed chords weren't confirmed before the recording ended."),
    ).toBeTruthy()

    cleanup()
    renderPanel({ committedUntil: 4 })
    expect(screen.queryByText(/Dashed chords/)).toBeNull()
  })
})

describe('ChordPanel sections (ADR-0046)', () => {
  it('shows no section lane while recording', () => {
    renderPanel({ sections, committedUntil: 0, practice: null })
    expect(screen.queryByRole('button', { name: 'Section A' })).toBeNull()
  })

  it('shows no section lane for a song without sections', () => {
    renderPanel({})
    expect(screen.queryByRole('button', { name: 'Section A' })).toBeNull()
  })

  it('loops a clicked section or chord and jumps to it; Set A/B only change the loop', () => {
    const onLoopPicked = vi.fn()
    const onLoopChange = vi.fn()
    renderPanel({ sections, practice: { ...practice, onLoopPicked, onLoopChange } })

    fireEvent.click(screen.getByRole('button', { name: 'Section B' }))
    fireEvent.click(screen.getByRole('button', { name: 'C' }))
    fireEvent.click(screen.getByRole('button', { name: 'Set A' }))
    fireEvent.click(screen.getByRole('button', { name: 'Clear loop' }))

    expect(onLoopPicked.mock.calls).toEqual([[{ start: 2, end: 4 }], [{ start: 0, end: 2 }]])
    expect(onLoopChange.mock.calls).toEqual([[null]])
  })
})
