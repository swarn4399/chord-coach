import { useState, type ChangeEvent } from 'react'
import { analyzeFile } from './api/analyze'
import type { Analysis } from './api/generated-types'
import { APP_NAME, APP_TAGLINE } from './app-info'
import { RecordControls } from './capture/RecordControls'
import { LookAhead } from './chart/LookAhead'
import { Timeline } from './chart/Timeline'
import { ViewToggle, type ChartView } from './chart/ViewToggle'
import { LoopControls } from './player/LoopControls'
import { Player } from './player/Player'
import { SpeedControls } from './player/SpeedControls'
import { loopFromChords, type Loop } from './player/loop'

type Status =
  | { kind: 'idle' }
  | { kind: 'analyzing' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; analysis: Analysis }

export default function App() {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [currentTime, setCurrentTime] = useState(0)
  const [loop, setLoop] = useState<Loop | null>(null)
  const [speed, setSpeed] = useState(1)
  const [view, setView] = useState<ChartView>('simple')

  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setAudioUrl(URL.createObjectURL(file))
    setCurrentTime(0)
    setLoop(null)
    setStatus({ kind: 'analyzing' })
    try {
      setStatus({ kind: 'ready', analysis: await analyzeFile(file) })
    } catch (error) {
      setStatus({ kind: 'error', message: String(error) })
    }
  }

  const events =
    status.kind !== 'ready'
      ? []
      : view === 'simple'
        ? status.analysis.simple_chord_events
        : status.analysis.chord_events

  return (
    <main>
      <h1>{APP_NAME}</h1>
      <p>{APP_TAGLINE}</p>
      {/* Both ways to bring audio in sit together (ADR-0040). */}
      <div className="sources">
        <input type="file" accept="audio/*" onChange={onFile} />
        <RecordControls />
      </div>
      {status.kind === 'analyzing' && <p>Analyzing… (this can take a while)</p>}
      {status.kind === 'error' && <p className="error">{status.message}</p>}
      {status.kind === 'ready' && audioUrl && (
        <>
          {/* Playback on top; the chord panel keeps what you read together (ADR-0038). */}
          <section className="playback" aria-label="Playback">
            <Player src={audioUrl} onTime={setCurrentTime} loop={loop} playbackRate={speed} />
            <SpeedControls speed={speed} onSpeedChange={setSpeed} />
          </section>
          <section className="chord-panel" aria-label="Chords">
            <div className="chord-panel-header">
              <ViewToggle view={view} onViewChange={setView} />
            </div>
            <LookAhead events={events} currentTime={currentTime} playbackRate={speed} />
            {/* Keyed by view: a click remembered in one view must not extend a range in the other. */}
            <Timeline
              key={view}
              events={events}
              currentTime={currentTime}
              loop={loop}
              onSelectChords={(first, last) => setLoop(loopFromChords(events, first, last))}
            />
            <LoopControls
              events={events}
              currentTime={currentTime}
              loop={loop}
              onLoopChange={setLoop}
            />
          </section>
        </>
      )}
    </main>
  )
}
