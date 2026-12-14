export type ChartView = 'simple' | 'detailed'

const VIEWS: readonly { view: ChartView; label: string }[] = [
  { view: 'simple', label: 'Simple' },
  { view: 'detailed', label: 'Detailed' },
]

type ViewToggleProps = {
  view: ChartView
  onViewChange: (view: ChartView) => void
}

/** Simple (fewer, steadier chords) or Detailed (every change); the current one is pressed. */
export function ViewToggle({ view, onViewChange }: ViewToggleProps) {
  return (
    <div className="view-toggle" role="group" aria-label="Chord view">
      {VIEWS.map((option) => (
        <button
          type="button"
          key={option.view}
          aria-pressed={option.view === view}
          onClick={() => onViewChange(option.view)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
