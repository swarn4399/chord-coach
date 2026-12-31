import { useEffect, useRef, useState, type RefObject } from 'react'
import type { Analysis, ChartMessage } from '../api/generated-types'
import { clock } from '../clock'
import { startMic, type MicCapture } from './mic'
import { TARGET_SAMPLE_RATE_HZ } from './resample'
import { CONNECTION_LOST, openRecordingStream, UNREACHABLE, type RecordingStream } from './stream'
import { encodeWav } from './wav'

/**
 * What a recording tells the page (ADR-0043). `started` once the mic is open; `progress`
 * with the seconds of audio recorded; each live `chart`; then `finished` with the
 * recording's URL (now the page's to revoke) and either the final chart, or, after a
 * failure, none.
 */
export type RecordingUpdate =
  | { kind: 'started' }
  | { kind: 'progress'; seconds: number }
  | { kind: 'chart'; chart: ChartMessage }
  | { kind: 'finished'; url: string; analysis: Analysis | null }

type Status =
  | { kind: 'idle' }
  | { kind: 'starting' }
  | { kind: 'recording'; seconds: number }
  | { kind: 'stopping'; seconds: number }
  | { kind: 'stopped'; seconds: number }
  | { kind: 'failed'; message: string }

const micErrorMessage = (error: unknown) => {
  if (error instanceof DOMException && error.name === 'NotAllowedError') {
    return "Microphone access was blocked; allow it in the browser's site settings."
  }
  if (error instanceof DOMException && error.name === 'NotFoundError') {
    return 'No microphone found.'
  }
  return String(error)
}

const join = (chunks: Float32Array[]) => {
  const joined = new Float32Array(chunks.reduce((total, chunk) => total + chunk.length, 0))
  let offset = 0
  for (const chunk of chunks) {
    joined.set(chunk, offset)
    offset += chunk.length
  }
  return joined
}

/**
 * One Record press to its end: the server stream, the mic, and what was captured
 * (ADR-0040, ADR-0041). The server connection opens before the mic; if it fails or
 * drops, the mic stops and what was captured still goes to the page (ADR-0043).
 */
class Recorder {
  private readonly onStatus: (status: Status) => void
  /** A ref, so the recorder, which outlives renders, reports to the current callback. */
  private readonly onRecording: RefObject<(update: RecordingUpdate) => void>
  private stream: RecordingStream | null = null
  private capture: MicCapture | null = null
  private chunks: Float32Array[] = []
  private samples = 0

  constructor(
    onStatus: (status: Status) => void,
    onRecording: RefObject<(update: RecordingUpdate) => void>,
  ) {
    this.onStatus = onStatus
    this.onRecording = onRecording
  }

  async record() {
    this.chunks = []
    this.samples = 0
    this.onStatus({ kind: 'starting' })
    try {
      this.stream = await openRecordingStream(
        (message) => this.fail(message),
        (chart) => this.onRecording.current({ kind: 'chart', chart }),
      )
    } catch {
      this.onStatus({ kind: 'failed', message: UNREACHABLE })
      return
    }
    let mic: MicCapture
    try {
      mic = await startMic((samples) => this.onChunk(samples))
    } catch (error) {
      this.release()
      this.onStatus({ kind: 'failed', message: micErrorMessage(error) })
      return
    }
    // The server may have failed while the mic was opening; fail() has said so.
    if (!this.stream) {
      void mic.stop()
      return
    }
    this.capture = mic
    this.onStatus({ kind: 'recording', seconds: 0 })
    this.onRecording.current({ kind: 'started' })
  }

  async stop() {
    const mic = this.capture
    const stream = this.stream
    if (!mic || !stream) return
    this.capture = null
    this.onStatus({ kind: 'stopping', seconds: this.seconds() })
    await mic.stop()
    try {
      const { analysis } = await stream.stop()
      this.onStatus({ kind: 'stopped', seconds: this.seconds() })
      this.onRecording.current({ kind: 'finished', url: this.recordingUrl(), analysis })
    } catch (error) {
      this.onStatus({ kind: 'failed', message: (error as Error).message })
      this.onRecording.current({ kind: 'finished', url: this.recordingUrl(), analysis: null })
    } finally {
      this.stream = null
    }
  }

  /** The page is going away. */
  dispose() {
    this.release()
  }

  // Chunks only count while the mic is held: any still in flight after Stop or a
  // failure are ignored, so the clock covers exactly what was sent.
  private onChunk(samples: Float32Array<ArrayBuffer>) {
    if (!this.capture) return
    this.chunks.push(samples)
    this.stream?.send(samples)
    this.samples += samples.length
    this.onStatus({ kind: 'recording', seconds: this.seconds() })
    this.onRecording.current({ kind: 'progress', seconds: this.seconds() })
  }

  /** Audio received, not time passed: the clock stops if the mic does (ADR-0066). */
  private seconds() {
    return this.samples / TARGET_SAMPLE_RATE_HZ
  }

  private fail(message: string) {
    // Before the mic opened, nothing was recorded and the page keeps what it had.
    const started = this.capture !== null
    this.release()
    this.onStatus({ kind: 'failed', message })
    if (started) this.onRecording.current({ kind: 'finished', url: this.recordingUrl(), analysis: null })
  }

  private release() {
    void this.capture?.stop()
    this.capture = null
    this.stream?.close()
    this.stream = null
  }

  /** The recording as a 32-bit float WAV; the page owns the URL from here. */
  private recordingUrl() {
    const wav = encodeWav(join(this.chunks), TARGET_SAMPLE_RATE_HZ)
    return URL.createObjectURL(new Blob([wav], { type: 'audio/wav' }))
  }
}

/** The failures the server-offline line covers; they clear once the server is back. */
const CONNECTION_MESSAGES = [UNREACHABLE, CONNECTION_LOST]

function useRecorder(onRecording: (update: RecordingUpdate) => void, serverOnline: boolean) {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  // Cleared when the server comes back, not merely while it's up: right after a drop the
  // page still thinks it's up until the next check, and the message must stay.
  const [wasOnline, setWasOnline] = useState(serverOnline)
  if (serverOnline !== wasOnline) {
    setWasOnline(serverOnline)
    if (serverOnline && status.kind === 'failed' && CONNECTION_MESSAGES.includes(status.message)) {
      setStatus({ kind: 'idle' })
    }
  }
  const latest = useRef(onRecording)
  useEffect(() => {
    latest.current = onRecording
  })
  const [recorder] = useState(() => new Recorder(setStatus, latest))
  useEffect(() => () => recorder.dispose(), [recorder])
  return { status, recorder }
}

type RecordControlsProps = {
  onRecording: (update: RecordingUpdate) => void
  /** While the server is offline Record is disabled; Stop never is (ADR-0044). */
  serverOnline: boolean
}

/**
 * Record/Stop for the mic, streaming to the server, with the time recorded. Screen readers
 * hear the start and the end, not each second (ADR-0066). The live charts and the finished
 * recording go to `onRecording`.
 */
export function RecordControls({ onRecording, serverOnline }: RecordControlsProps) {
  const { status, recorder } = useRecorder(onRecording, serverOnline)
  const recording = status.kind === 'recording' || status.kind === 'stopping'
  return (
    <>
      {status.kind === 'recording' ? (
        <button type="button" onClick={() => void recorder.stop()}>
          Stop
        </button>
      ) : (
        <button
          type="button"
          onClick={() => void recorder.record()}
          disabled={status.kind === 'starting' || status.kind === 'stopping' || !serverOnline}
        >
          {status.kind === 'starting' ? 'Starting…' : status.kind === 'stopping' ? 'Stopping…' : 'Record'}
        </button>
      )}
      <span className="record-status">
        <span role="status">
          {recording && 'Recording'}
          {status.kind === 'stopped' && `Recorded ${clock(status.seconds)}`}
        </span>
        {recording && <span>{clock(status.seconds)}</span>}
      </span>
      {status.kind === 'failed' && (
        <span className="error" role="alert">
          {status.message}
        </span>
      )}
    </>
  )
}
