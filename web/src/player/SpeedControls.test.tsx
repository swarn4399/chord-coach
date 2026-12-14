// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SpeedControls } from './SpeedControls'

// Task 2.5's gate (with Player.test.tsx and the LookAhead countdown test).
afterEach(cleanup)

const pressed = () =>
  screen
    .getAllByRole('button')
    .filter((button) => button.getAttribute('aria-pressed') === 'true')
    .map((button) => button.textContent)

describe('SpeedControls', () => {
  it('offers 0.5×, 0.75× and 1×, with the current speed pressed', () => {
    render(<SpeedControls speed={0.75} onSpeedChange={() => {}} />)

    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
      '0.5×',
      '0.75×',
      '1×',
    ])
    expect(pressed()).toEqual(['0.75×'])
  })

  it('reports the clicked speed', () => {
    const onSpeedChange = vi.fn()
    render(<SpeedControls speed={1} onSpeedChange={onSpeedChange} />)

    fireEvent.click(screen.getByRole('button', { name: '0.5×' }))

    expect(onSpeedChange).toHaveBeenCalledWith(0.5)
  })
})
