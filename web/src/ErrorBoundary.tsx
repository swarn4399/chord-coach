// Says what crashed instead of leaving a blank page (ADR-0056).
import { Component, type ReactNode } from 'react'

type Props = { children: ReactNode }
type State = { error: Error | null }

/** React catches drawing errors only in a class component's error hooks. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  render() {
    const { error } = this.state
    if (error === null) return this.props.children
    return (
      <main className="crashed" role="alert">
        <h1>Something went wrong on this page.</h1>
        <pre>{String(error)}</pre>
        <p>
          If you just updated the code, restart the server (<code>make serve</code>) and reload.
        </p>
        <button type="button" onClick={() => window.location.reload()}>
          Reload page
        </button>
      </main>
    )
  }
}
