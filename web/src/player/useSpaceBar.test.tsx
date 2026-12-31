// @vitest-environment jsdom
// Task 6.3: Space plays and pauses, unless the control was reached by keyboard (ADR-0067).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Player } from './Player'

let paused: boolean

const show = () => {
  render(
    <>
      <button type="button">Set A</button>
      <input aria-label="Title" />
      <input aria-label="File" type="file" />
      <div onKeyDown={(event) => event.key === 'ArrowRight' && event.preventDefault()}>
        <button type="button">Am7</button>
      </div>
      <Player src="song.mp3" onTime={() => {}} loop={null} playbackRate={1} seekTo={null} />
    </>,
  )
}

/** Presses Space where the focus is; true if the control there was left to act on it. */
const space = (init: KeyboardEventInit = {}) => {
  const at = document.activeElement ?? document.body
  const down = fireEvent.keyDown(at, { key: ' ', ...init })
  const up = fireEvent.keyUp(at, { key: ' ', ...init })
  return down && up
}
const click = (element: HTMLElement) => {
  fireEvent.pointerDown(element)
  element.focus()
}
const press = (key: string, element: HTMLElement) => {
  fireEvent.keyDown(document.activeElement ?? document.body, { key })
  element.focus()
}

beforeEach(() => {
  paused = true
  vi.spyOn(HTMLMediaElement.prototype, 'paused', 'get').mockImplementation(() => paused)
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(async () => {
    paused = false
  })
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {
    paused = true
  })
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Space', () => {
  it('plays, then pauses, without scrolling the page', () => {
    show()
    expect(space()).toBe(false)
    expect(paused).toBe(false)
    space()
    expect(paused).toBe(true)
  })

  it.each(['Set A', 'Am7'])('plays after %s was clicked, leaving the button alone', (name) => {
    show()
    click(screen.getByRole('button', { name }))
    expect(space()).toBe(false)
    expect(paused).toBe(false)
  })

  it('plays after a file was picked with the mouse', () => {
    show()
    click(screen.getByLabelText('File'))
    space()
    expect(paused).toBe(false)
  })

  it('is left to a button reached with Tab', () => {
    show()
    press('Tab', screen.getByRole('button', { name: 'Set A' }))
    expect(space()).toBe(true)
    expect(paused).toBe(true)
  })

  it('is left to a chord reached with the arrow keys', () => {
    show()
    const chord = screen.getByRole('button', { name: 'Am7' })
    click(chord)
    fireEvent.keyDown(chord, { key: 'ArrowRight' })
    expect(space()).toBe(true)
  })

  it('still plays after arrow keys that moved nothing', () => {
    show()
    const button = screen.getByRole('button', { name: 'Set A' })
    click(button)
    fireEvent.keyDown(button, { key: 'ArrowRight' })
    space()
    expect(paused).toBe(false)
  })

  it('types a space in a text box, however it was reached', () => {
    show()
    click(screen.getByLabelText('Title'))
    expect(space()).toBe(true)
    expect(paused).toBe(true)
  })

  it('is left to the player itself, which already plays and pauses', () => {
    show()
    const audio = document.querySelector('audio')!
    expect(fireEvent.keyDown(audio, { key: ' ' })).toBe(true)
    expect(paused).toBe(true)
  })

  it('toggles once while held, and not with Ctrl', () => {
    show()
    space()
    space({ repeat: true })
    expect(paused).toBe(false)
    space({ ctrlKey: true })
    expect(paused).toBe(false)
  })
})
