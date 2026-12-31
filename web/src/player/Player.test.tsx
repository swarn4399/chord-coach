// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Player } from './Player'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const audioIn = (container: HTMLElement): HTMLAudioElement => {
  const audio = container.querySelector('audio')
  if (!audio) throw new Error('no <audio> element')
  return audio
}

describe('Player speed', () => {
  it('plays at the chosen speed, keeping the pitch', () => {
    const props = { src: 'song.mp3', onTime: () => {}, loop: null, seekTo: null }
    const { container, rerender } = render(<Player {...props} playbackRate={1} />)
    rerender(<Player {...props} playbackRate={0.5} />)

    const audio = audioIn(container)
    expect(audio.playbackRate).toBe(0.5)
    expect(audio.defaultPlaybackRate).toBe(0.5)
    expect(audio.preservesPitch).toBe(true)
  })
})

describe('Player seeking (ADR-0046)', () => {
  it('jumps on each new request, and stays paused', () => {
    const props = { src: 'song.mp3', onTime: () => {}, loop: null, playbackRate: 1 }
    const { container, rerender } = render(<Player {...props} seekTo={null} />)
    const audio = audioIn(container)
    expect(audio.currentTime).toBe(0)

    rerender(<Player {...props} seekTo={{ time: 12 }} />)
    expect(audio.currentTime).toBeCloseTo(12, 2)
    expect(audio.paused).toBe(true)

    audio.currentTime = 20
    rerender(<Player {...props} seekTo={{ time: 12 }} />)
    expect(audio.currentTime).toBeCloseTo(12, 2)
  })
})

describe('Player landing on a chord', () => {
  // A chord's start is rarely a whole number of microseconds, and browsers drop the rest.
  const start = 7.592592592592593
  const truncating = (audio: HTMLAudioElement) => {
    let time = 0
    Object.defineProperty(audio, 'currentTime', {
      get: () => time,
      set: (seconds: number) => {
        time = Math.floor(seconds * 1e6) / 1e6
      },
    })
    return audio
  }

  it('never lands before it on a jump, which would show the chord before', () => {
    const props = { src: 'song.mp3', onTime: () => {}, loop: null, playbackRate: 1 }
    const { container, rerender } = render(<Player {...props} seekTo={null} />)
    const audio = truncating(audioIn(container))

    rerender(<Player {...props} seekTo={{ time: start }} />)

    expect(audio.currentTime).toBeGreaterThanOrEqual(start)
    expect(audio.currentTime).toBeCloseTo(start, 2)
  })

  it('never lands before it when the loop restarts', () => {
    const runFrame = stubFrames()
    const loop = { start, end: 10 }
    const { container } = render(
      <Player src="song.mp3" onTime={() => {}} loop={loop} playbackRate={1} seekTo={null} />,
    )
    const audio = truncating(audioIn(container))
    audio.dispatchEvent(new Event('play'))

    audio.currentTime = 10.1
    runFrame()

    expect(audio.currentTime).toBeGreaterThanOrEqual(start)
    expect(audio.currentTime).toBeCloseTo(start, 2)
  })
})

/** Animation frames the test runs by hand, one frame per call. */
const stubFrames = (): (() => void) => {
  const frames = new Map<number, FrameRequestCallback>()
  let next = 0
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
    frames.set(++next, callback)
    return next
  })
  vi.stubGlobal('cancelAnimationFrame', (id: number) => frames.delete(id))
  return () => {
    const pending = [...frames.values()]
    frames.clear()
    for (const callback of pending) callback(0)
  }
}

describe('Player looping', () => {
  it('keeps reporting and looping when the loop changes mid-playback', () => {
    const runFrame = stubFrames()
    const onTime = vi.fn()
    const props = { src: 'song.mp3', onTime, playbackRate: 1, seekTo: null }
    const { container, rerender } = render(<Player {...props} loop={null} />)
    const audio = audioIn(container)
    Object.defineProperty(audio, 'paused', { value: false })
    audio.dispatchEvent(new Event('play'))

    rerender(<Player {...props} loop={{ start: 13.4, end: 25.7 }} />)
    audio.currentTime = 20
    runFrame()
    expect(onTime).toHaveBeenLastCalledWith(20)

    audio.currentTime = 25.8
    runFrame()
    expect(audio.currentTime).toBeCloseTo(13.4, 2)
  })
})
