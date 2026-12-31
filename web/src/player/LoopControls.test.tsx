// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChordEvent } from '../api/generated-types'
import { LoopControls } from './LoopControls'

// Task 2.4's gate (with Timeline.test.tsx): A-B looping snapped to chord changes.
const chord = (start_time: number, end_time: number): ChordEvent => ({
  start_time,
  end_time,
  root_pitch_class: 0,
  quality: 'maj',
})

// 0-2 | 2-4.5 | 4.5-7
const events = [chord(0, 2), chord(2, 4.5), chord(4.5, 7)]

afterEach(cleanup)

describe('LoopControls', () => {
  it('sets A and B at the playback position, snapped to chord changes', () => {
    const onLoopChange = vi.fn()
    const { rerender } = render(
      <LoopControls events={events} currentTime={2.3} loop={null} onLoopChange={onLoopChange} />,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Set A' }))

    rerender(
      <LoopControls events={events} currentTime={6.4} loop={null} onLoopChange={onLoopChange} />,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Set B' }))

    expect(onLoopChange).toHaveBeenCalledWith({ start: 2, end: 7 })
  })

  it('explains how to make a loop', () => {
    render(<LoopControls events={events} currentTime={0} loop={null} onLoopChange={() => {}} />)

    const hint = screen.getByText(/press Set A, then Set B/).textContent
    expect(hint).toContain('a chord or a section')
    expect(hint).toContain('shift-click')
    expect(hint).toContain('Space plays and pauses')
  })

  it('keeps Set B disabled until A is set', () => {
    render(<LoopControls events={events} currentTime={1} loop={null} onLoopChange={() => {}} />)

    expect(screen.getByRole('button', { name: 'Set B' }).hasAttribute('disabled')).toBe(true)
  })

  it('clears the loop', () => {
    const onLoopChange = vi.fn()
    render(
      <LoopControls
        events={events}
        currentTime={1}
        loop={{ start: 2, end: 7 }}
        onLoopChange={onLoopChange}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Clear loop' }))

    expect(onLoopChange).toHaveBeenCalledWith(null)
  })

  it.each([
    [{ start: 2, end: 67.25 }, 'Loop 0:02.0 – 1:07.3'],
    [null, 'No loop'],
  ])('labels the loop %o as "%s"', (loop, label) => {
    render(<LoopControls events={events} currentTime={0} loop={loop} onLoopChange={() => {}} />)

    expect(screen.getByLabelText('Loop').textContent).toBe(label)
  })
})

// Task 4.5: the Fix chord button (ADR-0054).
describe('LoopControls Fix chord', () => {
  const show = (fixChord?: { enabled: boolean; onClick: () => void }) =>
    render(
      <LoopControls
        events={events}
        currentTime={0}
        loop={null}
        onLoopChange={() => {}}
        fixChord={fixChord}
      />,
    )

  it('has no Fix chord button for a song that cannot be fixed', () => {
    show()

    expect(screen.queryByRole('button', { name: 'Fix chord' })).toBeNull()
  })

  it('greys Fix chord out with a hint until one chord is looped', () => {
    show({ enabled: false, onClick: () => {} })

    expect((screen.getByRole('button', { name: 'Fix chord' }) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByText('Click one chord to fix it.')).toBeTruthy()
  })

  it('opens the fix panel when enabled', () => {
    const onClick = vi.fn()
    show({ enabled: true, onClick })

    fireEvent.click(screen.getByRole('button', { name: 'Fix chord' }))

    expect(onClick).toHaveBeenCalled()
    expect(screen.queryByText('Click one chord to fix it.')).toBeNull()
  })
})
