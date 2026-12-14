// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ViewToggle } from './ViewToggle'

// Task 2.6's gate: the Simple/Detailed toggle.
afterEach(cleanup)

const pressed = () =>
  screen
    .getAllByRole('button')
    .filter((button) => button.getAttribute('aria-pressed') === 'true')
    .map((button) => button.textContent)

describe('ViewToggle', () => {
  it('offers Simple and Detailed, with the current view pressed', () => {
    render(<ViewToggle view="simple" onViewChange={() => {}} />)

    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
      'Simple',
      'Detailed',
    ])
    expect(pressed()).toEqual(['Simple'])
  })

  it('reports the clicked view', () => {
    const onViewChange = vi.fn()
    render(<ViewToggle view="simple" onViewChange={onViewChange} />)

    fireEvent.click(screen.getByRole('button', { name: 'Detailed' }))

    expect(onViewChange).toHaveBeenCalledWith('detailed')
  })
})
