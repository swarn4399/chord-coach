// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorBoundary } from './ErrorBoundary'

function Crash(): never {
  throw new TypeError("Cannot read properties of undefined (reading 'find')")
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('ErrorBoundary', () => {
  it('shows its children while nothing crashes', () => {
    render(<ErrorBoundary>fine</ErrorBoundary>)

    expect(screen.getByText('fine')).toBeTruthy()
  })

  it('shows the error, the restart hint and a reload button when a child crashes', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const reload = vi.fn()
    vi.stubGlobal('location', { reload })
    render(
      <ErrorBoundary>
        <Crash />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert').textContent).toContain(
      "TypeError: Cannot read properties of undefined (reading 'find')",
    )
    expect(screen.getByText(/restart the server/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Reload page' }))
    expect(reload).toHaveBeenCalledOnce()
  })
})
