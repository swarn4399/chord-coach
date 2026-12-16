// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { sampleAnalysis, sampleChartMessage } from '../api/generated-fixtures'
import { CONNECTION_LOST, openRecordingStream, UNREACHABLE } from './stream'

/** Records what the client sends; the test plays the server's side. */
class FakeSocket {
  static last: FakeSocket
  readonly url: string
  sent: (string | Float32Array)[] = []
  closed = false
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null

  constructor(url: string) {
    this.url = url
    FakeSocket.last = this
  }

  send(data: string | Float32Array) {
    this.sent.push(data)
  }

  close() {
    this.closed = true
  }

  reply(message: object) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
}

const open = async (
  onFailure: (message: string) => void = () => {},
  onChart: (chart: unknown) => void = () => {},
) => {
  const opening = openRecordingStream(onFailure, onChart)
  FakeSocket.last.onopen?.()
  return { stream: await opening, socket: FakeSocket.last }
}

beforeEach(() => vi.stubGlobal('WebSocket', FakeSocket))
afterEach(() => vi.unstubAllGlobals())

describe('openRecordingStream', () => {
  it('connects to /record and sends start, the audio, then stop', async () => {
    const { stream, socket } = await open()
    const chunk = Float32Array.of(0.1, -0.2)
    stream.send(chunk)
    const stopped = stream.stop()
    socket.reply({ type: 'stopped', samples: 2, analysis: sampleAnalysis })

    expect(socket.url).toBe(`ws://${location.host}/record`)
    expect(JSON.parse(socket.sent[0] as string)).toEqual({
      type: 'start',
      protocol_version: 2,
      clip: { sample_rate_hz: 22050, channels: 1, source: 'mic' },
    })
    expect(socket.sent[1]).toBe(chunk)
    expect(JSON.parse(socket.sent[2] as string)).toEqual({ type: 'stop' })
    expect(await stopped).toEqual({ samples: 2, analysis: sampleAnalysis })
    expect(socket.closed).toBe(true)
  })

  it('passes each live chart on, while recording and while stopping', async () => {
    const onFailure = vi.fn()
    const onChart = vi.fn()
    const { stream, socket } = await open(onFailure, onChart)
    socket.reply(sampleChartMessage)
    const stopped = stream.stop()
    socket.reply(sampleChartMessage)
    socket.reply({ type: 'stopped', samples: 0, analysis: sampleAnalysis })

    expect(onChart.mock.calls).toEqual([[sampleChartMessage], [sampleChartMessage]])
    expect((await stopped).samples).toBe(0)
    expect(onFailure).not.toHaveBeenCalled()
  })

  it('rejects when the server can not be reached', async () => {
    const opening = openRecordingStream(() => {}, () => {})
    FakeSocket.last.onclose?.()
    await expect(opening).rejects.toThrow(UNREACHABLE)
  })

  it.each([
    ['a server error', (socket: FakeSocket) => socket.reply({ type: 'error', message: 'bad' }), 'bad'],
    ['a dropped connection', (socket: FakeSocket) => socket.onclose?.(), CONNECTION_LOST],
  ])('reports %s while recording', async (_name, fail, message) => {
    const onFailure = vi.fn()
    const { socket } = await open(onFailure)
    fail(socket)
    expect(onFailure).toHaveBeenCalledExactlyOnceWith(message)
  })

  it('rejects a pending stop on a server error, without also reporting a failure', async () => {
    const onFailure = vi.fn()
    const { stream, socket } = await open(onFailure)
    const stopped = stream.stop()
    socket.reply({ type: 'error', message: 'bad' })
    socket.onclose?.()
    await expect(stopped).rejects.toThrow('bad')
    expect(onFailure).not.toHaveBeenCalled()
  })

  it('reports nothing after the page closes it', async () => {
    const onFailure = vi.fn()
    const { stream, socket } = await open(onFailure)
    stream.close()
    socket.onclose?.()
    expect(socket.closed).toBe(true)
    expect(onFailure).not.toHaveBeenCalled()
  })
})
