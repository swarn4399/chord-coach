// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { sampleAnalysis, sampleChartMessage } from './api/generated-fixtures'
import type { ChartMessage } from './api/generated-types'
import { useServerOnline } from './api/health'
import { startMic, type MicCapture } from './capture/mic'
import {
  CONNECTION_LOST,
  openRecordingStream,
  UNREACHABLE,
  type FinalChart,
  type RecordingStream,
} from './capture/stream'

// The real mic module loads an AudioWorklet, which jsdom can't.
vi.mock('./capture/mic', () => ({ startMic: vi.fn() }))
// Its timing is health.test.ts's; here each test says whether the server is up.
vi.mock('./api/health', () => ({ useServerOnline: vi.fn() }))
vi.mock('./capture/stream', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./capture/stream')>()),
  openRecordingStream: vi.fn(),
}))

// Task 2.7's gate: where each group of controls sits (ADR-0038).
beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(sampleAnalysis), { status: 200 })),
  )
  URL.createObjectURL = () => 'blob:song'
  vi.mocked(useServerOnline).mockReturnValue(true)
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

describe('App with a recording (ADR-0043)', () => {
  let sendChunk: (samples: Float32Array<ArrayBuffer>) => void
  let pushChart: (chart: ChartMessage) => void
  let failStream: (message: string) => void
  let finishStop: (final: FinalChart) => void

  beforeEach(() => {
    vi.mocked(startMic).mockImplementation(async (onChunk) => {
      sendChunk = onChunk
      return { stop: async () => {} } as unknown as MicCapture
    })
    vi.mocked(openRecordingStream).mockImplementation(async (onFailure, onChart) => {
      failStream = onFailure
      pushChart = onChart
      const stream = {
        send: () => {},
        stop: () => new Promise<FinalChart>((resolve) => (finishStop = resolve)),
        close: () => {},
      }
      return stream as unknown as RecordingStream
    })
  })

  const fileInput = () => document.querySelector('input[type="file"]') as HTMLInputElement
  const record = () =>
    act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
  const stop = () =>
    act(async () => fireEvent.click(screen.getByRole('button', { name: 'Stop' })))

  it('keeps the loaded song when Record fails to start', async () => {
    vi.mocked(openRecordingStream).mockRejectedValue(new Error(UNREACHABLE))
    await loadSong()
    await record()

    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
    expect(screen.getByLabelText('Now playing')).toBeTruthy()
  })

  it('replaces the song with the live chart while recording', async () => {
    await loadSong()
    await record()

    const chords = screen.getByRole('region', { name: 'Chords' })
    expect(screen.queryByRole('region', { name: 'Playback' })).toBeNull()
    expect(within(chords).getByRole('group', { name: 'Chord view' })).toBeTruthy()
    expect(within(chords).queryByLabelText('Now playing')).toBeNull()
    expect(within(chords).getByText('First chords in a few seconds…')).toBeTruthy()
    expect(fileInput().disabled).toBe(true)

    act(() => sendChunk(new Float32Array(2205)))
    act(() => pushChart(sampleChartMessage))
    expect(within(chords).getByRole('button', { name: 'Am7' })).toBeTruthy()
    expect(within(chords).queryByText('First chords in a few seconds…')).toBeNull()
  })

  it('makes the finished recording the song, with its final chart', async () => {
    render(<App />)
    await record()
    act(() => pushChart(sampleChartMessage))
    await stop()
    expect(fileInput().disabled).toBe(true) // still stopping
    await act(async () => finishStop({ samples: 2205, analysis: sampleAnalysis }))

    const playback = screen.getByRole('region', { name: 'Playback' })
    expect(playback.querySelector('audio')?.getAttribute('src')).toBe('blob:song')
    expect(screen.getByLabelText('Now playing')).toBeTruthy()
    expect(screen.queryByText(/Dashed chords/)).toBeNull()
    expect(fileInput().disabled).toBe(false)
  })

  it('keeps the last live chart when the server fails, saying how much it covers', async () => {
    render(<App />)
    await record()
    act(() => pushChart(sampleChartMessage))
    act(() => failStream(CONNECTION_LOST))

    expect(screen.getByText(CONNECTION_LOST)).toBeTruthy()
    expect(screen.getByText('The chart covers the first 2 s.')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Am7' })).toBeTruthy()
  })

  it('keeps the recording playable when the server fails before any chart', async () => {
    render(<App />)
    await record()
    act(() => failStream(CONNECTION_LOST))

    expect(screen.getByText('No chords arrived before the recording ended.')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
  })
})

describe('App with the server offline (ADR-0044)', () => {
  const offline = 'Analysis server offline — start it with make serve'
  const setServerOnline = (online: boolean) => vi.mocked(useServerOnline).mockReturnValue(online)
  const offlineLine = () => document.querySelector('.server-offline')

  it('says so and disables loading a file and recording', () => {
    setServerOnline(false)
    const { container } = render(<App />)

    expect(offlineLine()?.textContent).toBe(offline)
    expect((container.querySelector('input[type="file"]') as HTMLInputElement).disabled).toBe(true)
    expect((screen.getByRole('button', { name: 'Record' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('keeps a loaded song playable and loopable', async () => {
    const { container, rerender } = render(<App />)
    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    fireEvent.change(input, { target: { files: [new File(['x'], 'song.mp3')] } })
    await screen.findByRole('region', { name: 'Chords' })
    setServerOnline(false)
    rerender(<App />)

    expect(offlineLine()).not.toBeNull()

    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Set A' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('clears the line and the lost-connection message when the server is back', async () => {
    vi.mocked(startMic).mockImplementation(async () => ({ stop: async () => {} }) as unknown as MicCapture)
    let failStream: (message: string) => void = () => {}
    vi.mocked(openRecordingStream).mockImplementation(async (onFailure) => {
      failStream = onFailure
      return { send: () => {}, stop: async () => ({}), close: () => {} } as unknown as RecordingStream
    })
    const { rerender } = render(<App />)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
    act(() => failStream(CONNECTION_LOST))
    setServerOnline(false)
    rerender(<App />)
    expect(offlineLine()?.textContent).toBe(offline)

    setServerOnline(true)
    rerender(<App />)
    expect(offlineLine()).toBeNull()
    expect(screen.queryByText(CONNECTION_LOST)).toBeNull()
    expect(screen.getByText('No chords arrived before the recording ended.')).toBeTruthy()
  })
})

describe('App sections (ADR-0046)', () => {
  it('loops a clicked section and moves playback to its start', async () => {
    const { container, chords } = await loadSong()
    const audio = container.querySelector('audio') as HTMLAudioElement
    audio.currentTime = 1.5

    fireEvent.click(within(chords).getByRole('button', { name: 'Section A' }))

    expect(within(chords).getByLabelText('Loop').textContent).toBe('Loop 0:00.0 – 0:02.3')
    expect(audio.currentTime).toBe(0)
  })
})
