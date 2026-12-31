// @vitest-environment jsdom
// Task 6.3: one Tab stop per strip of the timeline, arrow keys inside it (ADR-0067).
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Loop } from '../player/loop'
import { useLane } from './useLane'

// A 0-2 | B 2-4 | gap | C 6-8
const spans = [
  { start_time: 0, end_time: 2 },
  { start_time: 2, end_time: 4 },
  { start_time: 6, end_time: 8 },
]

function Strip(props: { currentTime: number; loop?: Loop | null; onMove?: () => void }) {
  const { lane, item } = useLane({
    label: 'Chords',
    spans,
    loop: null,
    onMove: () => {},
    ...props,
  })
  return (
    <>
      <div {...lane}>
        {spans.map((span, index) => (
          <button type="button" key={span.start_time} {...item(index, index === 1 && 'Fixed')}>
            {'ABC'[index]}
          </button>
        ))}
      </div>
      <button type="button">after</button>
    </>
  )
}

const button = (name: string) => screen.getByRole('button', { name })
const tabStops = () =>
  screen
    .getAllByRole('button')
    .filter((b) => b.tabIndex === 0 && b.textContent !== 'after')
    .map((b) => b.textContent)
const press = (key: string, init = {}) =>
  fireEvent.keyDown(document.activeElement!, { key, ...init })
const focused = () => document.activeElement?.textContent

afterEach(cleanup)

describe('useLane', () => {
  it('is entered at the item playing now, or the last one started in a gap', () => {
    const { rerender } = render(<Strip currentTime={0} />)
    expect(tabStops()).toEqual(['A'])
    rerender(<Strip currentTime={3} />)
    expect(tabStops()).toEqual(['B'])
    rerender(<Strip currentTime={5} />)
    expect(tabStops()).toEqual(['B'])
  })

  it('moves with the arrow keys, Home and End, stopping at the ends', () => {
    render(<Strip currentTime={0} />)
    act(() => button('A').focus())
    const visited = ['ArrowRight', 'End', 'ArrowRight', 'ArrowLeft', 'Home', 'ArrowLeft'].map(
      (key) => {
        press(key)
        return focused()
      },
    )
    expect(visited).toEqual(['B', 'C', 'C', 'B', 'A', 'A'])
  })

  it('keeps its Tab stop on the focused item while the song plays on', () => {
    const { rerender } = render(<Strip currentTime={0} />)
    act(() => button('A').focus())
    press('End')
    rerender(<Strip currentTime={3} />)
    expect(tabStops()).toEqual(['C'])

    act(() => button('after').focus())
    expect(tabStops()).toEqual(['B'])
  })

  it('says when the user moves, and leaves Alt+arrow to the browser', () => {
    const onMove = vi.fn()
    render(<Strip currentTime={0} onMove={onMove} />)
    act(() => button('A').focus())
    expect(press('ArrowRight', { altKey: true })).toBe(true)
    expect(focused()).toBe('A')
    expect(onMove).not.toHaveBeenCalled()
    expect(press('ArrowRight')).toBe(false)
    expect(onMove).toHaveBeenCalledOnce()
  })

  it('names the strip, and says what is playing and what is looped', () => {
    render(<Strip currentTime={3} loop={{ start: 2, end: 8 }} />)
    expect(screen.getByRole('toolbar', { name: 'Chords' })).toBeTruthy()
    expect(['A', 'B', 'C'].map((n) => button(n).getAttribute('aria-current'))).toEqual([
      null,
      'true',
      null,
    ])
    expect(['A', 'B', 'C'].map((n) => button(n).getAttribute('aria-description'))).toEqual([
      null,
      'Fixed, in the loop',
      'in the loop',
    ])
  })
})
