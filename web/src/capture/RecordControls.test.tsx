// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { startMic, type MicCapture } from './mic'
import { RecordControls } from './RecordControls'

vi.mock('./mic', () => ({ startMic: vi.fn() }))

let sendChunk: (samples: Float32Array) => void
let stopMic: ReturnType<typeof vi.fn>
let now: number

/** Makes `startMic` succeed once `resolve` is called, keeping its chunk callback. */
const fakeMic = () => {
  let resolve: () => void = () => {}
  vi.mocked(startMic).mockImplementation(
    (onChunk) =>
      new Promise<MicCapture>((done) => {
        sendChunk = onChunk
        resolve = () => done({ stop: stopMic as MicCapture['stop'] })
      }),
  )
  return () => resolve()
}

const startRecording = async () => {
  const grant = fakeMic()
  render(<RecordControls />)
  fireEvent.click(screen.getByRole('button', { name: 'Record' }))
  await act(async () => grant())
}

/** Sends `count` chunks of 2,205 samples, 100 ms apart. */
const sendChunks = (count: number) => {
  for (let i = 0; i < count; i++) {
    now += 100
    act(() => sendChunk(new Float32Array(2205)))
  }
}

beforeEach(() => {
  now = 0
  vi.spyOn(performance, 'now').mockImplementation(() => now)
  stopMic = vi.fn(async () => {})
  URL.createObjectURL = () => 'blob:recording'
  URL.revokeObjectURL = () => {}
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('RecordControls', () => {
  it('shows a disabled "Starting…" while the mic is being opened', () => {
    fakeMic()
    render(<RecordControls />)
    fireEvent.click(screen.getByRole('button', { name: 'Record' }))
    const button = screen.getByRole('button', { name: 'Starting…' })
    expect((button as HTMLButtonElement).disabled).toBe(true)
  })

  it('shows the time, samples, measured rate and chunks while recording', async () => {
    await startRecording()
    sendChunks(10)
    expect(screen.getByRole('status').textContent).toBe(
      'Recording: 1.0 s, 22,050 samples ≈ 22,050 Hz, 10 chunks',
    )
    expect(screen.getByRole('button', { name: 'Stop' })).toBeTruthy()
  })

  it('releases the mic on Stop, keeps the final counts and offers playback', async () => {
    await startRecording()
    sendChunks(3)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Stop' })))

    expect(stopMic).toHaveBeenCalledOnce()
    expect(screen.getByRole('status').textContent).toBe(
      'Recorded: 0.3 s, 6,615 samples ≈ 22,050 Hz, 3 chunks',
    )
    expect(document.querySelector('audio')?.getAttribute('src')).toBe('blob:recording')
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it('ignores chunks that arrive after Stop', async () => {
    await startRecording()
    sendChunks(1)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Stop' })))
    sendChunks(1)
    expect(screen.getByRole('status').textContent).toContain('1 chunks')
  })

  it.each([
    ['NotAllowedError', "Microphone access was blocked; allow it in the browser's site settings."],
    ['NotFoundError', 'No microphone found.'],
    ['NotReadableError', 'NotReadableError: busy'],
  ])('explains a %s and returns to Record', async (name, message) => {
    vi.mocked(startMic).mockRejectedValue(new DOMException('busy', name))
    render(<RecordControls />)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
    expect(screen.getByText(message)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it('releases the mic if the page goes away mid-recording', async () => {
    await startRecording()
    cleanup()
    expect(stopMic).toHaveBeenCalledOnce()
  })
})
