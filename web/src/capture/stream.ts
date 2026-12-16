// Streams one mic recording to the server's `/record` WebSocket, protocol v2 (ADR-0041, ADR-0042).
import type {
  Analysis,
  ChartMessage,
  ErrorMessage,
  StartMessage,
  StopMessage,
  StoppedMessage,
} from '../api/generated-types'
import { TARGET_SAMPLE_RATE_HZ } from './resample'

export const UNREACHABLE = "Couldn't reach the analysis server."
export const CONNECTION_LOST =
  'The connection to the analysis server was lost during this recording.'

const START: StartMessage = {
  type: 'start',
  protocol_version: 2,
  clip: { sample_rate_hz: TARGET_SAMPLE_RATE_HZ, channels: 1, source: 'mic' },
}
const STOP: StopMessage = { type: 'stop' }

export type RecordingStream = {
  /** Sends one chunk as float32 samples (little-endian, as every browser platform is). */
  send: (samples: Float32Array<ArrayBuffer>) => void
  /** Ends the recording; resolves with what the server buffered and its final chart. */
  stop: () => Promise<FinalChart>
  /** Closes the connection without stopping, e.g. when the page goes away. */
  close: () => void
}

export type FinalChart = { samples: number; analysis: Analysis }

type Outcome = FinalChart | { message: string }

/**
 * Connects and sends `start`. Rejects with UNREACHABLE if the connection can't be
 * opened. Each live chart goes to `onChart`. Afterwards, a server error or a dropped
 * connection rejects a pending `stop`, or otherwise is passed to `onFailure`.
 */
export function openRecordingStream(
  onFailure: (message: string) => void,
  onChart: (chart: ChartMessage) => void,
): Promise<RecordingStream> {
  const socket = new WebSocket(`ws://${location.host}/record`)
  let stopping: { resolve: (final: FinalChart) => void; reject: (error: Error) => void } | null =
    null
  let finished = false

  const finish = (outcome: Outcome) => {
    if (finished) return
    finished = true
    socket.close()
    if ('samples' in outcome) stopping?.resolve(outcome)
    else if (stopping) stopping.reject(new Error(outcome.message))
    else onFailure(outcome.message)
  }

  const stream: RecordingStream = {
    send: (samples) => socket.send(samples),
    stop: () =>
      new Promise((resolve, reject) => {
        stopping = { resolve, reject }
        socket.send(JSON.stringify(STOP))
      }),
    close: () => {
      finished = true
      socket.close()
    },
  }

  return new Promise((resolve, reject) => {
    let opened = false
    socket.onopen = () => {
      opened = true
      socket.send(JSON.stringify(START))
      resolve(stream)
    }
    socket.onmessage = (event: MessageEvent<string>) => {
      const message = JSON.parse(event.data) as ChartMessage | StoppedMessage | ErrorMessage
      if ('committed_until' in message) {
        if (!finished) onChart(message)
        return
      }
      finish(
        'samples' in message
          ? { samples: message.samples, analysis: message.analysis }
          : { message: message.message },
      )
    }
    socket.onclose = () => {
      if (opened) finish({ message: CONNECTION_LOST })
      else reject(new Error(UNREACHABLE))
    }
  })
}
