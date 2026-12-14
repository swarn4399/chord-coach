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
    const { container, rerender } = render(
      <Player src="song.mp3" onTime={() => {}} loop={null} playbackRate={1} />,
    )
    rerender(<Player src="song.mp3" onTime={() => {}} loop={null} playbackRate={0.5} />)

    const audio = audioIn(container)
    expect(audio.playbackRate).toBe(0.5)
    expect(audio.defaultPlaybackRate).toBe(0.5)
    expect(audio.preservesPitch).toBe(true)
  })
})
