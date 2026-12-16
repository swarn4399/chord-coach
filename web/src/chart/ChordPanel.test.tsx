// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { ChordEvent } from '../api/generated-types'
import { ChordPanel, type Practice } from './ChordPanel'

const chord = (start_time: number, end_time: number, root_pitch_class: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class,
  quality: 'maj',
})

// C 0-2 | F 2-4
const events = [chord(0, 2, 0), chord(2, 4, 5)]
const practice: Practice = { loop: null, onLoopChange: () => {}, playbackRate: 1 }

const renderPanel = (
  overrides: Partial<{
    events: ChordEvent[]
    committedUntil: number | null
    practice: Practice | null
  }>,
) =>
  render(
    <ChordPanel
      events={events}
      committedUntil={null}
      currentTime={0}
      view="simple"
      onViewChange={() => {}}
      practice={practice}
      {...overrides}
    />,
  )

afterEach(cleanup)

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

describe('ChordPanel for a song', () => {
  it('has the look-ahead and loop buttons, and no recording notes', () => {
    renderPanel({})

    expect(screen.getByLabelText('Now playing')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Set A' })).toBeTruthy()
    expect(screen.queryByText(/Dashed chords/)).toBeNull()
  })

  it('notes dashed chords kept from a failed recording, only if there are any', () => {
    renderPanel({ committedUntil: 2 })
    expect(screen.getByText("Dashed chords weren't confirmed before the recording ended.")).toBeTruthy()

    cleanup()
    renderPanel({ committedUntil: 4 })
    expect(screen.queryByText(/Dashed chords/)).toBeNull()
  })
})
