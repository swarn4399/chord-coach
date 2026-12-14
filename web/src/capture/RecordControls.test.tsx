// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { startMic, type MicCapture } from './mic'
import { RecordControls } from './RecordControls'
import { openRecordingStream, UNREACHABLE, type RecordingStream } from './stream'

vi.mock('./mic', () => ({ startMic: vi.fn() }))
vi.mock('./stream', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./stream')>()),
  openRecordingStream: vi.fn(),
}))

let sendChunk: (samples: Float32Array<ArrayBuffer>) => void
let failStream: (message: string) => void
let mic: { stop: ReturnType<typeof vi.fn> }
let stream: { send: ReturnType<typeof vi.fn>; stop: ReturnType<typeof vi.fn>; close: ReturnType<typeof vi.fn> }
let now: number

/** Makes `startMic` succeed once the returned function is called. */
const fakeMic = () => {
  let grant: () => void = () => {}
  vi.mocked(startMic).mockImplementation(
    (onChunk) =>
      new Promise<MicCapture>((resolve) => {
        sendChunk = onChunk
        grant = () => resolve(mic as unknown as MicCapture)
      }),
  )
  return () => grant()
}

const clickRecord = () => fireEvent.click(screen.getByRole('button', { name: 'Record' }))
const clickStop = () => act(async () => fireEvent.click(screen.getByRole('button', { name: 'Stop' })))

const startRecording = async () => {
  const grant = fakeMic()
  render(<RecordControls />)
  await act(async () => clickRecord()) // the stream opens, then the mic is asked for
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
  mic = { stop: vi.fn(async () => {}) }
  stream = { send: vi.fn(), stop: vi.fn(async () => 6615), close: vi.fn() }
  vi.mocked(openRecordingStream).mockImplementation(async (onFailure) => {
    failStream = onFailure
    return stream as unknown as RecordingStream
  })
  URL.createObjectURL = () => 'blob:recording'
  URL.revokeObjectURL = () => {}
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('RecordControls', () => {
  it('shows a disabled "Starting…" while the mic is being opened', async () => {
    fakeMic()
    render(<RecordControls />)
    await act(async () => clickRecord())
    const button = screen.getByRole('button', { name: 'Starting…' })
    expect((button as HTMLButtonElement).disabled).toBe(true)
  })

  it('streams each chunk and shows the time, samples, measured rate and chunks', async () => {
    await startRecording()
    sendChunks(10)
    expect(stream.send).toHaveBeenCalledTimes(10)
    expect(screen.getByRole('status').textContent).toBe(
      'Recording: 1.0 s, 22,050 samples ≈ 22,050 Hz, 10 chunks',
    )
  })

  it('on Stop releases the mic, shows both counts and offers playback', async () => {
    await startRecording()
    sendChunks(3)
    await clickStop()

    expect(mic.stop).toHaveBeenCalledOnce()
    expect(stream.stop).toHaveBeenCalledOnce()
    expect(screen.getByRole('status').textContent).toBe(
      'Recorded: 0.3 s, 6,615 samples ≈ 22,050 Hz, 3 chunks · server received 6,615 samples',
    )
    expect(document.querySelector('audio')?.getAttribute('src')).toBe('blob:recording')
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it('shows a disabled "Stopping…" until the server replies', async () => {
    stream.stop.mockReturnValue(new Promise(() => {}))
    await startRecording()
    await clickStop()
    const button = screen.getByRole('button', { name: 'Stopping…' })
    expect((button as HTMLButtonElement).disabled).toBe(true)
  })

  it('neither sends nor counts chunks that arrive after Stop', async () => {
    await startRecording()
    sendChunks(1)
    await clickStop()
    sendChunks(1)
    expect(stream.send).toHaveBeenCalledOnce()
    expect(screen.getByRole('status').textContent).toContain('1 chunks')
  })

  it('never opens the mic when the server is unreachable', async () => {
    vi.mocked(openRecordingStream).mockRejectedValue(new Error(UNREACHABLE))
    render(<RecordControls />)
    await act(async () => clickRecord())
    expect(screen.getByText(UNREACHABLE)).toBeTruthy()
    expect(startMic).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it('stops the mic when the server fails mid-recording, keeping playback', async () => {
    await startRecording()
    sendChunks(2)
    act(() => failStream('Lost the connection to the analysis server.'))

    expect(mic.stop).toHaveBeenCalledOnce()
    expect(screen.getByText('Lost the connection to the analysis server.')).toBeTruthy()
    expect(document.querySelector('audio')?.getAttribute('src')).toBe('blob:recording')
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it('stops the mic once it opens if the server failed meanwhile', async () => {
    const grant = fakeMic()
    render(<RecordControls />)
    await act(async () => clickRecord())
    act(() => failStream('bad start'))
    await act(async () => grant())

    expect(mic.stop).toHaveBeenCalledOnce()
    expect(screen.getByText('bad start')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it.each([
    ['NotAllowedError', "Microphone access was blocked; allow it in the browser's site settings."],
    ['NotFoundError', 'No microphone found.'],
    ['NotReadableError', 'NotReadableError: busy'],
  ])('explains a %s, closes the stream and returns to Record', async (name, message) => {
    vi.mocked(startMic).mockRejectedValue(new DOMException('busy', name))
    render(<RecordControls />)
    await act(async () => clickRecord())
    expect(screen.getByText(message)).toBeTruthy()
    expect(stream.close).toHaveBeenCalledOnce()
    expect(screen.getByRole('button', { name: 'Record' })).toBeTruthy()
  })

  it('releases the mic and the stream if the page goes away mid-recording', async () => {
    await startRecording()
    cleanup()
    expect(mic.stop).toHaveBeenCalledOnce()
    expect(stream.close).toHaveBeenCalledOnce()
  })
})
