import { useEffect, useState } from 'react'
import { startMic, type MicCapture } from './mic'
import { TARGET_SAMPLE_RATE_HZ } from './resample'
import { openRecordingStream, UNREACHABLE, type RecordingStream } from './stream'
import { encodeWav } from './wav'

type Stats = { seconds: number; samples: number; chunks: number }

type Status =
  | { kind: 'idle' }
  | { kind: 'starting' }
  | { kind: 'recording'; stats: Stats }
  | { kind: 'stopping'; stats: Stats }
  | { kind: 'stopped'; stats: Stats; serverSamples: number; url: string }
  | { kind: 'failed'; message: string; url: string | null }

const NO_AUDIO: Stats = { seconds: 0, samples: 0, chunks: 0 }

const number = (n: number) => n.toLocaleString('en-US')

/** The measured rate is samples received ÷ time elapsed, so a wrong rate shows up. */
const describeStats = (verb: string, { seconds, samples, chunks }: Stats) => {
  const rate = seconds > 0 ? Math.round(samples / seconds) : 0
  return `${verb}: ${seconds.toFixed(1)} s, ${number(samples)} samples ≈ ${number(rate)} Hz, ${chunks} chunks`
}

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
 * drops, the mic stops and what was captured stays playable.
 */
class Recorder {
  private readonly onStatus: (status: Status) => void
  private stream: RecordingStream | null = null
  private capture: MicCapture | null = null
  private chunks: Float32Array[] = []
  private stats = NO_AUDIO
  private startedAt = 0
  private playbackUrl: string | null = null

  constructor(onStatus: (status: Status) => void) {
    this.onStatus = onStatus
  }

  async record() {
    this.releasePlayback()
    this.chunks = []
    this.stats = NO_AUDIO
    this.onStatus({ kind: 'starting' })
    try {
      this.stream = await openRecordingStream((message) => this.fail(message))
    } catch {
      this.onStatus({ kind: 'failed', message: UNREACHABLE, url: null })
      return
    }
    let mic: MicCapture
    try {
      mic = await startMic((samples) => this.onChunk(samples))
    } catch (error) {
      this.release()
      this.onStatus({ kind: 'failed', message: micErrorMessage(error), url: null })
      return
    }
    // The server may have failed while the mic was opening; fail() has said so.
    if (!this.stream) {
      void mic.stop()
      return
    }
    this.capture = mic
    this.startedAt = performance.now()
    this.onStatus({ kind: 'recording', stats: NO_AUDIO })
  }

  async stop() {
    const mic = this.capture
    const stream = this.stream
    if (!mic || !stream) return
    this.capture = null
    this.onStatus({ kind: 'stopping', stats: this.stats })
    await mic.stop()
    try {
      const serverSamples = await stream.stop()
      this.onStatus({ kind: 'stopped', stats: this.stats, serverSamples, url: this.playback() })
    } catch (error) {
      this.onStatus({ kind: 'failed', message: (error as Error).message, url: this.playback() })
    } finally {
      this.stream = null
    }
  }

  /** The page is going away. */
  dispose() {
    this.release()
    this.releasePlayback()
  }

  // Chunks only count while the mic is held: any still in flight after Stop or a
  // failure are ignored, so the page's count is exactly what was sent.
  private onChunk(samples: Float32Array<ArrayBuffer>) {
    if (!this.capture) return
    this.chunks.push(samples)
    this.stream?.send(samples)
    this.stats = {
      seconds: (performance.now() - this.startedAt) / 1000,
      samples: this.stats.samples + samples.length,
      chunks: this.stats.chunks + 1,
    }
    this.onStatus({ kind: 'recording', stats: this.stats })
  }

  private fail(message: string) {
    this.release()
    this.onStatus({ kind: 'failed', message, url: this.chunks.length > 0 ? this.playback() : null })
  }

  private release() {
    void this.capture?.stop()
    this.capture = null
    this.stream?.close()
    this.stream = null
  }

  private playback() {
    this.releasePlayback()
    const wav = encodeWav(join(this.chunks), TARGET_SAMPLE_RATE_HZ)
    this.playbackUrl = URL.createObjectURL(new Blob([wav], { type: 'audio/wav' }))
    return this.playbackUrl
  }

  private releasePlayback() {
    if (this.playbackUrl) URL.revokeObjectURL(this.playbackUrl)
    this.playbackUrl = null
  }
}

function useRecorder() {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  const [recorder] = useState(() => new Recorder(setStatus))
  useEffect(() => () => recorder.dispose(), [recorder])
  return { status, recorder }
}

const statusLine = (status: Status) => {
  switch (status.kind) {
    case 'recording':
    case 'stopping':
      return describeStats('Recording', status.stats)
    case 'stopped':
      return `${describeStats('Recorded', status.stats)} · server received ${number(status.serverSamples)} samples`
    default:
      return null
  }
}

/**
 * Record/Stop for the mic, streaming to the server, with a status line showing the
 * audio arriving, and after Stop a player for the 22.05 kHz recording.
 */
export function RecordControls() {
  const { status, recorder } = useRecorder()
  const line = statusLine(status)
  const playbackUrl = status.kind === 'stopped' || status.kind === 'failed' ? status.url : null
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
          disabled={status.kind === 'starting' || status.kind === 'stopping'}
        >
          {status.kind === 'starting' ? 'Starting…' : status.kind === 'stopping' ? 'Stopping…' : 'Record'}
        </button>
      )}
      {line && <span role="status">{line}</span>}
      {status.kind === 'failed' && <span className="error">{status.message}</span>}
      {playbackUrl && <audio className="recording-playback" controls src={playbackUrl} />}
    </>
  )
}
