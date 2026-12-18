import { useState, type ChangeEvent } from 'react'
import { analyzeFile } from './api/analyze'
import type { Analysis, ChartMessage } from './api/generated-types'
import { useServerOnline } from './api/health'
import { APP_NAME, APP_TAGLINE } from './app-info'
import { RecordControls, type RecordingUpdate } from './capture/RecordControls'
import { ChordPanel } from './chart/ChordPanel'
import type { ChartView } from './chart/ViewToggle'
import { Player } from './player/Player'
import { SpeedControls } from './player/SpeedControls'
import type { Loop } from './player/loop'

/**
 * The current song: a loaded file or a recording, whichever came in last (ADR-0043).
 * A recording shows its live chart, then becomes the song when it finishes. If it
 * failed, the song keeps the last live chart, its commit line and a note on how much
 * it covers.
 */
type Status =
  | { kind: 'idle' }
  | { kind: 'analyzing' }
  | { kind: 'error'; message: string }
  | { kind: 'recording'; chart: ChartMessage | null }
  | {
      kind: 'ready'
      analysis: Analysis | null
      committedUntil: number | null
      coverage: string | null
    }

const coverage = (chart: ChartMessage | null) => {
  const end = chart?.analysis.chord_events.at(-1)?.end_time
  return end === undefined
    ? 'No chords arrived before the recording ended.'
    : `The chart covers the first ${Math.round(end)} s.`
}

/** The song a finished recording becomes: its final chart, or else its last live one. */
const recorded = (previous: Status, analysis: Analysis | null): Status => {
  if (analysis) return { kind: 'ready', analysis, committedUntil: null, coverage: null }
  const chart = previous.kind === 'recording' ? previous.chart : null
  return {
    kind: 'ready',
    analysis: chart?.analysis ?? null,
    committedUntil: chart?.committed_until ?? null,
    coverage: coverage(chart),
  }
}

const chartOf = (status: Status) =>
  status.kind === 'ready'
    ? { analysis: status.analysis, committedUntil: status.committedUntil }
    : status.kind === 'recording'
      ? { analysis: status.chart?.analysis ?? null, committedUntil: status.chart?.committed_until ?? 0 }
      : null

export default function App() {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [currentTime, setCurrentTime] = useState(0)
  const [loop, setLoop] = useState<Loop | null>(null)
  // A new object per request, so picking the same loop again jumps again (ADR-0046).
  const [seekTo, setSeekTo] = useState<{ time: number } | null>(null)
  const [speed, setSpeed] = useState(1)
  const [view, setView] = useState<ChartView>('simple')
  const serverOnline = useServerOnline()

  const replaceSong = (url: string | null) => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setAudioUrl(url)
    setCurrentTime(0)
    setLoop(null)
  }

  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    replaceSong(URL.createObjectURL(file))
    setStatus({ kind: 'analyzing' })
    // A recording started meanwhile replaces the file, so its result is dropped.
    const settle = (next: Status) =>
      setStatus((previous) => (previous.kind === 'analyzing' ? next : previous))
    try {
      const analysis = await analyzeFile(file)
      settle({ kind: 'ready', analysis, committedUntil: null, coverage: null })
    } catch (error) {
      settle({ kind: 'error', message: String(error) })
    }
  }

  const onRecording = (update: RecordingUpdate) => {
    if (update.kind === 'started') {
      replaceSong(null)
      setStatus({ kind: 'recording', chart: null })
    } else if (update.kind === 'progress') {
      setCurrentTime(update.seconds)
    } else if (update.kind === 'chart') {
      setStatus({ kind: 'recording', chart: update.chart })
    } else {
      replaceSong(update.url)
      setStatus((previous) => recorded(previous, update.analysis))
    }
  }

  const chart = chartOf(status)
  const analysis = chart?.analysis
  const events = !analysis
    ? []
    : view === 'simple'
      ? analysis.simple_chord_events
      : analysis.chord_events
  const ready = status.kind === 'ready' && audioUrl !== null
  const pickLoop = (picked: Loop) => {
    setLoop(picked)
    setSeekTo({ time: picked.start })
  }

  return (
    <main>
      <h1>{APP_NAME}</h1>
      <p>{APP_TAGLINE}</p>
      {/* Both ways to bring audio in sit together (ADR-0040). */}
      <div className="sources">
        <input
          type="file"
          accept="audio/*"
          onChange={onFile}
          disabled={status.kind === 'recording' || !serverOnline}
        />
        <RecordControls onRecording={onRecording} serverOnline={serverOnline} />
        {/* Shown only when something is wrong (ADR-0044). */}
        {!serverOnline && (
          <span className="server-offline" role="status">
            Analysis server offline — start it with <code>make serve</code>
          </span>
        )}
      </div>
      {status.kind === 'analyzing' && <p>Analyzing… (this can take a while)</p>}
      {status.kind === 'error' && <p className="error">{status.message}</p>}
      {status.kind === 'ready' && status.coverage && <p className="error">{status.coverage}</p>}
      {/* Playback on top; the chord panel keeps what you read together (ADR-0038). */}
      {ready && (
        <section className="playback" aria-label="Playback">
          <Player
            src={audioUrl}
            onTime={setCurrentTime}
            loop={loop}
            playbackRate={speed}
            seekTo={seekTo}
          />
          <SpeedControls speed={speed} onSpeedChange={setSpeed} />
        </section>
      )}
      {chart && (ready || status.kind === 'recording') && (
        <ChordPanel
          events={events}
          sections={analysis?.sections ?? []}
          committedUntil={chart.committedUntil}
          currentTime={currentTime}
          view={view}
          onViewChange={setView}
          practice={
            ready
              ? { loop, onLoopChange: setLoop, onLoopPicked: pickLoop, playbackRate: speed }
              : null
          }
        />
      )}
    </main>
  )
}
