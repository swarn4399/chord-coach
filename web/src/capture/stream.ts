// Streams one mic recording to the server's `/record` WebSocket, protocol v2 (ADR-0041, ADR-0042).
import type {
  ChartMessage,
  ErrorMessage,
  StartMessage,
  StopMessage,
  StoppedMessage,
} from '../api/generated-types'
import { TARGET_SAMPLE_RATE_HZ } from './resample'

export const UNREACHABLE = "Couldn't reach the analysis server."
export const CONNECTION_LOST = 'Lost the connection to the analysis server.'

const START: StartMessage = {
  type: 'start',
  protocol_version: 2,
  clip: { sample_rate_hz: TARGET_SAMPLE_RATE_HZ, channels: 1, source: 'mic' },
}
const STOP: StopMessage = { type: 'stop' }

export type RecordingStream = {
  /** Sends one chunk as float32 samples (little-endian, as every browser platform is). */
  send: (samples: Float32Array<ArrayBuffer>) => void
  /** Ends the recording; resolves with the number of samples the server buffered. */
  stop: () => Promise<number>
  /** Closes the connection without stopping, e.g. when the page goes away. */
  close: () => void
}

type Outcome = { samples: number } | { message: string }

/**
 * Connects and sends `start`. Rejects with UNREACHABLE if the connection can't be
 * opened. Afterwards, a server error or a dropped connection rejects a pending `stop`,
 * or otherwise is passed to `onFailure`.
 */
export function openRecordingStream(onFailure: (message: string) => void): Promise<RecordingStream> {
  const socket = new WebSocket(`ws://${location.host}/record`)
  let stopping: { resolve: (samples: number) => void; reject: (error: Error) => void } | null =
    null
  let finished = false

  const finish = (outcome: Outcome) => {
    if (finished) return
    finished = true
    socket.close()
    if ('samples' in outcome) stopping?.resolve(outcome.samples)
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
      // Live charts aren't shown yet; the page draws them from task 3.3b.
      if ('committed_until' in message) return
      finish('samples' in message ? { samples: message.samples } : { message: message.message })
    }
    socket.onclose = () => {
      if (opened) finish({ message: CONNECTION_LOST })
      else reject(new Error(UNREACHABLE))
    }
  })
}
