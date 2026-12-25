// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { KeyStretch } from '../api/generated-types'
import { KeyMarks } from './KeyMarks'

// A minor 0-10 | C major 10-20 | A minor 20-30
const root_names: KeyStretch['root_names'] = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
const keys: KeyStretch[] = [
  { start_time: 0, end_time: 10, key: { tonic_pitch_class: 9, mode: 'minor' }, root_names },
  { start_time: 10, end_time: 20, key: { tonic_pitch_class: 0, mode: 'major' }, root_names },
  { start_time: 20, end_time: 30, key: { tonic_pitch_class: 9, mode: 'minor' }, root_names },
]

afterEach(cleanup)

describe('KeyMarks (ADR-0057)', () => {
  it('marks where each change starts, on the timeline scale, with the new key', () => {
    const { container } = render(<KeyMarks keys={keys} pxPerSecond={80} />)

    const marks = [...container.querySelectorAll<HTMLElement>('.key-mark')]
    expect(marks.map((mark) => mark.style.left)).toEqual(['800px', '1600px'])
    expect(screen.getByText('→ C major')).toBeTruthy()
    expect(screen.getByText('→ A minor')).toBeTruthy()
  })

  it('marks nothing for a song in one key', () => {
    const { container } = render(<KeyMarks keys={keys.slice(0, 1)} pxPerSecond={80} />)

    expect(container.querySelector('.key-mark')).toBeNull()
  })
})
