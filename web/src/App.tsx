import { useState, type ChangeEvent } from 'react'
import { analyzeFile } from './api/analyze'
import type { Analysis } from './api/generated-types'
import { APP_NAME, APP_TAGLINE } from './app-info'
import { LookAhead } from './chart/LookAhead'
import { Timeline } from './chart/Timeline'
import { Player } from './player/Player'

type Status =
  | { kind: 'idle' }
  | { kind: 'analyzing' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; analysis: Analysis }

export default function App() {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [currentTime, setCurrentTime] = useState(0)

  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setAudioUrl(URL.createObjectURL(file))
    setCurrentTime(0)
    setStatus({ kind: 'analyzing' })
    try {
      setStatus({ kind: 'ready', analysis: await analyzeFile(file) })
    } catch (error) {
      setStatus({ kind: 'error', message: String(error) })
    }
  }

  return (
    <main>
      <h1>{APP_NAME}</h1>
      <p>{APP_TAGLINE}</p>
      <input type="file" accept="audio/*" onChange={onFile} />
      {status.kind === 'analyzing' && <p>Analyzing… (this can take a while)</p>}
      {status.kind === 'error' && <p className="error">{status.message}</p>}
      {status.kind === 'ready' && audioUrl && (
        <>
          <Player src={audioUrl} onTime={setCurrentTime} />
          <LookAhead events={status.analysis.chord_events} currentTime={currentTime} />
          <Timeline events={status.analysis.chord_events} currentTime={currentTime} />
        </>
      )}
    </main>
  )
}
