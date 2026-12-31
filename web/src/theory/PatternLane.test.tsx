// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { samplePattern } from '../api/generated-fixtures'
import type { Pattern } from '../api/generated-types'
import { PatternLane } from './PatternLane'

const pattern = (
  name: Pattern['name'],
  start_time: number,
  end_time: number,
  repeats = 1,
): Pattern => ({ ...samplePattern, name, start_time, end_time, repeats })

// ii-V-I 0-6 | doo-wop twice 4-20, sharing the chord at 4-6 | II-V-I 30-36
const patterns = [
  pattern('ii-V-I', 0, 6),
  pattern('doo-wop', 4, 20, 2),
  pattern('II-V-I', 30, 36),
]

const renderLane = (props: Partial<Parameters<typeof PatternLane>[0]> = {}) =>
  render(
    <PatternLane
      patterns={patterns}
      currentTime={25}
      loop={null}
      pxPerSecond={10}
      onSelectPattern={() => {}}
      onMove={() => {}}
      {...props}
    />,
  )

const marks = () => screen.getAllByRole('button')
const marked = (name: string) => marks().map((mark) => mark.classList.contains(name))

afterEach(cleanup)

describe('PatternLane (ADR-0062)', () => {
  it('names each pattern on the timeline scale, with a count when it repeats', () => {
    renderLane()

    expect(marks().map((mark) => mark.textContent)).toEqual([
      'ii–V–I',
      'Doo-wop ×2',
      'II–V–I (major II)',
    ])
    expect(marks()[1].style.left).toBe('40px')
    expect(marks()[1].style.width).toBe('160px')
  })

  it('marks the pattern under the playhead, the later one on a shared chord', () => {
    renderLane({ currentTime: 2 })
    expect(marked('current')).toEqual([true, false, false])

    cleanup()
    renderLane({ currentTime: 5 })
    expect(marked('current')).toEqual([false, true, false])

    cleanup()
    renderLane({ currentTime: 25 })
    expect(marked('current')).toEqual([false, false, false])
  })

  it('marks the patterns inside the loop', () => {
    renderLane({ loop: { start: 0, end: 20 } })

    expect(marked('in-loop')).toEqual([true, true, false])
  })

  it('selects a clicked pattern', () => {
    const onSelectPattern = vi.fn()
    renderLane({ onSelectPattern })

    fireEvent.click(marks()[1])

    expect(onSelectPattern.mock.calls).toEqual([[patterns[1]]])
  })
})
