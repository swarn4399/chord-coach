// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { sampleAnalysis } from './api/generated-fixtures'

// The real mic module loads an AudioWorklet, which jsdom can't.
vi.mock('./capture/mic', () => ({ startMic: vi.fn() }))

// Task 2.7's gate: where each group of controls sits (ADR-0038).
beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(sampleAnalysis), { status: 200 })),
  )
  URL.createObjectURL = () => 'blob:song'
  URL.revokeObjectURL = () => {}
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const loadSong = async () => {
  const { container } = render(<App />)
  const input = container.querySelector('input[type="file"]')
  if (!input) throw new Error('no file input')
  fireEvent.change(input, { target: { files: [new File(['x'], 'song.mp3')] } })
  return { container, chords: await screen.findByRole('region', { name: 'Chords' }) }
}

const comesBefore = (first: Element, second: Element) =>
  (first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0

describe('App layout', () => {
  it('puts the Record button beside the file picker', () => {
    const { container } = render(<App />)
    const sources = container.querySelector('input[type="file"]')?.parentElement
    expect(sources?.contains(screen.getByRole('button', { name: 'Record' }))).toBe(true)
  })

  it('puts the audio player and speed buttons together in the playback row', async () => {
    const { container } = await loadSong()

    const playback = screen.getByRole('region', { name: 'Playback' })
    expect(playback.contains(container.querySelector('audio'))).toBe(true)
    expect(within(playback).getByRole('group', { name: 'Speed' })).toBeTruthy()
    expect(within(playback).queryByRole('group', { name: 'Chord view' })).toBeNull()
  })

  it('orders the chord panel: view toggle, look-ahead, timeline, loop buttons', async () => {
    const { chords } = await loadSong()

    const panel = within(chords)
    const inOrder = [
      panel.getByRole('group', { name: 'Chord view' }),
      panel.getByLabelText('Now playing'),
      chords.querySelector('.timeline'),
      panel.getByRole('button', { name: 'Set A' }),
    ]
    expect(inOrder.every((element) => element !== null)).toBe(true)
    for (let i = 1; i < inOrder.length; i += 1) {
      expect(comesBefore(inOrder[i - 1] as Element, inOrder[i] as Element)).toBe(true)
    }
    expect(comesBefore(screen.getByRole('region', { name: 'Playback' }), chords)).toBe(true)
  })
})
