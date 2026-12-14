const SPEEDS = [0.5, 0.75, 1] as const

type SpeedControlsProps = {
  speed: number
  onSpeedChange: (speed: number) => void
}

/** One button per playback speed; the current one is pressed. */
export function SpeedControls({ speed, onSpeedChange }: SpeedControlsProps) {
  return (
    <div className="speed-controls" role="group" aria-label="Speed">
      {SPEEDS.map((option) => (
        <button
          type="button"
          key={option}
          aria-pressed={option === speed}
          onClick={() => onSpeedChange(option)}
        >
          {option}×
        </button>
      ))}
    </div>
  )
}
