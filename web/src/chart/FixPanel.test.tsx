// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChordEvent, Correction } from '../api/generated-types'
import { QUALITIES, SIMPLE_QUALITIES } from '../api/generated-vocab'
import { FixPanel } from './FixPanel'

// Task 4.5: fixing one chord (ADR-0054).
const G: ChordEvent = {
  start_time: 62,
  end_time: 65.25,
  root_pitch_class: 7,
  quality: 'maj',
  alternatives: [
    { root_pitch_class: 4, quality: 'min7', probability: 0.12 },
    { root_pitch_class: 11, quality: 'min', probability: 0.05 },
  ],
}

const fixOfG: Correction = {
  id: 'c1',
  analysis_id: 'a1',
  original: { ...G, root_pitch_class: 9, quality: 'min7' },
  corrected: G,
  created_at: '2026-12-21T12:00:00Z',
}

afterEach(cleanup)

const show = (props: Partial<Parameters<typeof FixPanel>[0]> = {}) => {
  const handlers = {
    onFix: vi.fn(async () => {}),
    onUndo: vi.fn(async () => {}),
    onCancel: vi.fn(),
  }
  render(<FixPanel chord={G} view="detailed" fix={undefined} {...handlers} {...props} />)
  return handlers
}

const group = (name: string) => screen.getByRole('group', { name })

describe('FixPanel', () => {
  it('names the chord and its span, and offers the suggestions best first without numbers', () => {
    show()

    expect(screen.getByRole('heading').textContent).toBe('Fix G (1:02.0 – 1:05.3)')
    const choices = screen.getAllByRole('button').map((button) => button.textContent)
    expect(choices).toEqual(['Em7', 'Bm', 'Other…', 'Cancel'])
  })

  it('saves a suggestion', () => {
    const { onFix } = show()

    fireEvent.click(screen.getByRole('button', { name: 'Em7' }))

    expect(onFix).toHaveBeenCalledWith(4, 'min7')
  })

  it('opens Other… on the chord’s own root, so a same-root fix is one tap', () => {
    const { onFix } = show()

    fireEvent.click(screen.getByRole('button', { name: 'Other…' }))

    const pressed = within(group('Root')).getByRole('button', { pressed: true })
    expect(pressed.textContent).toBe('G')
    fireEvent.click(within(group('Quality')).getByRole('button', { name: 'G7' }))
    expect(onFix).toHaveBeenCalledWith(7, '7')
  })

  it('picks any other root, then any quality, with Other…', () => {
    const { onFix } = show()

    fireEvent.click(screen.getByRole('button', { name: 'Other…' }))
    fireEvent.click(within(group('Root')).getByRole('button', { name: 'D' }))
    fireEvent.click(within(group('Quality')).getByRole('button', { name: 'Dsus4' }))

    expect(onFix).toHaveBeenCalledWith(2, 'sus4')
  })

  it('offers all qualities in the Detailed view and the Simple ones in the Simple view', () => {
    const count = (view: 'simple' | 'detailed') => {
      show({ view })
      fireEvent.click(screen.getByRole('button', { name: 'Other…' }))
      const n = within(group('Quality')).getAllByRole('button').length
      cleanup()
      return n
    }

    expect(count('detailed')).toBe(QUALITIES.length)
    expect(count('simple')).toBe(SIMPLE_QUALITIES.length)
  })

  it('offers undo for a fixed chord, naming what the model said', () => {
    const { onUndo } = show({ fix: fixOfG })

    fireEvent.click(screen.getByRole('button', { name: 'Undo fix (was Am7)' }))

    expect(onUndo).toHaveBeenCalledWith(fixOfG)
  })

  it('shows why a fix was refused', async () => {
    show({ onFix: vi.fn(async () => Promise.reject(new Error("unknown chord quality 'x'"))) })

    fireEvent.click(screen.getByRole('button', { name: 'Em7' }))

    expect(await waitFor(() => screen.getByText("unknown chord quality 'x'"))).toBeTruthy()
  })

  it('cancels', () => {
    const { onCancel } = show()

    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(onCancel).toHaveBeenCalled()
  })
})

describe('FixPanel spelling (ADR-0059)', () => {
  const FLATS = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
  const Db: ChordEvent = {
    start_time: 0,
    end_time: 2,
    root_pitch_class: 1,
    quality: 'maj',
    alternatives: [{ root_pitch_class: 10, quality: 'min', probability: 0.2 }],
  }

  it('spells the chord, its suggestions and the Other… roots for the key', () => {
    show({ chord: Db, label: { root_name: 'Db', numeral: 'I' }, rootNames: FLATS })

    expect(screen.getByRole('heading').textContent).toBe('Fix Db (0:00.0 – 0:02.0)')
    expect(screen.getByRole('button', { name: 'Bbm' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Other…' }))
    expect(within(group('Root')).getByRole('button', { name: 'Gb' })).toBeTruthy()
  })
})
