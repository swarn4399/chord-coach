import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CONTRACTS_VERSION } from './generated-vocab'
import { CHECK_INTERVAL_MS, CHECK_TIMEOUT_MS, watchServer } from './health'

const health = (contractsVersion?: number) =>
  new Response(JSON.stringify({ status: 'ok', contracts_version: contractsVersion }))

/** `fetch` answers with each of these in turn; 'hang' never answers until aborted. */
const answer = (...replies: ('ok' | 'old' | 'error' | 'unreachable' | 'hang')[]) => {
  const fetchMock = vi.fn((_url: string, init?: RequestInit) => {
    const reply = replies.shift() ?? 'ok'
    if (reply === 'ok') return Promise.resolve(health(CONTRACTS_VERSION))
    if (reply === 'old') return Promise.resolve(health(CONTRACTS_VERSION - 1))
    if (reply === 'error') return Promise.resolve(new Response('', { status: 502 }))
    if (reply === 'unreachable') return Promise.reject(new TypeError('Failed to fetch'))
    return new Promise<Response>((_resolve, reject) =>
      init?.signal?.addEventListener('abort', () => reject(new DOMException('', 'AbortError'))),
    )
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('watchServer', () => {
  it('checks straight away, then every 5 s', async () => {
    const fetchMock = answer('ok', 'ok')
    const onAnswer = vi.fn()
    const stop = watchServer(onAnswer)
    await vi.advanceTimersByTimeAsync(0)
    expect(fetchMock).toHaveBeenCalledWith('/health', expect.anything())
    expect(onAnswer.mock.calls).toEqual([['online']])

    await vi.advanceTimersByTimeAsync(CHECK_INTERVAL_MS)
    expect(onAnswer.mock.calls).toEqual([['online'], ['online']])
    stop()
  })

  it.each([
    ['an error status (the proxy with the API down)', 'error' as const],
    ['a network error', 'unreachable' as const],
  ])('reports offline on %s, and online again on the next success', async (_name, reply) => {
    answer(reply, 'ok')
    const onAnswer = vi.fn()
    const stop = watchServer(onAnswer)
    await vi.advanceTimersByTimeAsync(CHECK_INTERVAL_MS)

    expect(onAnswer.mock.calls).toEqual([['offline'], ['online']])
    stop()
  })

  it('reports outdated when the server speaks other contracts', async () => {
    answer('old')
    const onAnswer = vi.fn()
    const stop = watchServer(onAnswer)
    await vi.advanceTimersByTimeAsync(0)

    expect(onAnswer.mock.calls).toEqual([['outdated']])
    stop()
  })

  it('reports offline when a check takes longer than 2 s', async () => {
    answer('hang')
    const onAnswer = vi.fn()
    const stop = watchServer(onAnswer)
    await vi.advanceTimersByTimeAsync(CHECK_TIMEOUT_MS - 1)
    expect(onAnswer).not.toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(1)
    expect(onAnswer.mock.calls).toEqual([['offline']])
    stop()
  })

  it('stops checking, and reports nothing more, once stopped', async () => {
    const fetchMock = answer('hang')
    const onAnswer = vi.fn()
    const stop = watchServer(onAnswer)
    stop()
    await vi.advanceTimersByTimeAsync(3 * CHECK_INTERVAL_MS)

    expect(fetchMock).toHaveBeenCalledOnce()
    expect(onAnswer).not.toHaveBeenCalled()
  })
})
