import { useEffect, useRef, useState } from 'react'
import { startMic, type MicCapture } from './mic'
import { TARGET_SAMPLE_RATE_HZ } from './resample'
import { encodeWav } from './wav'

type Stats = { seconds: number; samples: number; chunks: number }

type Status =
  | { kind: 'idle' }
  | { kind: 'starting' }
  | { kind: 'recording'; stats: Stats }
  | { kind: 'stopped'; stats: Stats; url: string }
  | { kind: 'error'; message: string }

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

/** Mic recording state: starts and stops the mic, counting what arrives. */
function useMicRecording() {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  const capture = useRef<MicCapture | null>(null)
  const chunks = useRef<Float32Array[]>([])
  const stats = useRef<Stats>(NO_AUDIO)
  const startedAt = useRef(0)
  const playbackUrl = useRef<string | null>(null)

  const releasePlayback = () => {
    if (playbackUrl.current) URL.revokeObjectURL(playbackUrl.current)
    playbackUrl.current = null
  }

  useEffect(
    () => () => {
      void capture.current?.stop()
      releasePlayback()
    },
    [],
  )

  // Chunks only arrive while `capture` is set: the first is ~100 ms after the mic
  // starts, and any still in flight after Stop are ignored.
  const onChunk = (samples: Float32Array) => {
    if (!capture.current) return
    chunks.current.push(samples)
    stats.current = {
      seconds: (performance.now() - startedAt.current) / 1000,
      samples: stats.current.samples + samples.length,
      chunks: stats.current.chunks + 1,
    }
    setStatus({ kind: 'recording', stats: stats.current })
  }

  const record = async () => {
    releasePlayback()
    chunks.current = []
    stats.current = NO_AUDIO
    setStatus({ kind: 'starting' })
    try {
      capture.current = await startMic(onChunk)
      startedAt.current = performance.now()
      setStatus({ kind: 'recording', stats: NO_AUDIO })
    } catch (error) {
      setStatus({ kind: 'error', message: micErrorMessage(error) })
    }
  }

  const stop = async () => {
    const running = capture.current
    capture.current = null
    await running?.stop()
    const wav = encodeWav(join(chunks.current), TARGET_SAMPLE_RATE_HZ)
    playbackUrl.current = URL.createObjectURL(new Blob([wav], { type: 'audio/wav' }))
    setStatus({ kind: 'stopped', stats: stats.current, url: playbackUrl.current })
  }

  return { status, record, stop }
}

/**
 * Record/Stop for the mic, with a status line showing the audio arriving, and after
 * Stop a player for the 22.05 kHz recording (ADR-0040).
 */
export function RecordControls() {
  const { status, record, stop } = useMicRecording()
  return (
    <>
      {status.kind === 'recording' ? (
        <button type="button" onClick={stop}>
          Stop
        </button>
      ) : (
        <button type="button" onClick={record} disabled={status.kind === 'starting'}>
          {status.kind === 'starting' ? 'Starting…' : 'Record'}
        </button>
      )}
      {status.kind === 'recording' && (
        <span role="status">{describeStats('Recording', status.stats)}</span>
      )}
      {status.kind === 'stopped' && (
        <span role="status">{describeStats('Recorded', status.stats)}</span>
      )}
      {status.kind === 'error' && <span className="error">{status.message}</span>}
      {status.kind === 'stopped' && (
        <audio className="recording-playback" controls src={status.url} />
      )}
    </>
  )
}
