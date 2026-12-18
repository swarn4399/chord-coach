// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Player } from './Player'

afterEach(cleanup)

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
    expect(audio.currentTime).toBe(12)
    expect(audio.paused).toBe(true)

    audio.currentTime = 20
    rerender(<Player {...props} seekTo={{ time: 12 }} />)
    expect(audio.currentTime).toBe(12)
  })
})
