import { useCallback, useEffect, useState, type ChangeEvent } from 'react'
import { analyzeFile } from './api/analyze'
import type { Analysis, ChartMessage, Correction, OpenedSong, SongListing } from './api/generated-types'
import { useServerStatus } from './api/health'
import {
  correctionId,
  deleteSong,
  fixChord,
  listSongs,
  openSong,
  renameSong,
  songAudioUrl,
  songId,
  undoFix,
} from './api/songs'
import { APP_NAME, APP_TAGLINE } from './app-info'
import { RecordControls, type RecordingUpdate } from './capture/RecordControls'
import { ChordPanel, type Fixes } from './chart/ChordPanel'
import type { ChartView } from './chart/ViewToggle'
import { SongList } from './library/SongList'
import { Player } from './player/Player'
import { SpeedControls } from './player/SpeedControls'
import type { Loop } from './player/loop'

/**
 * The current song: a loaded file or a recording, whichever came in last (ADR-0043).
 * A recording shows its live chart, then becomes the song when it finishes. If it
 * failed, the song keeps the last live chart, its commit line and a note on how much
 * it covers. A saved upload opened from the list has no audio until its file is picked
 * again (`fileToPick`, ADR-0052). A saved song's chart comes with the user's fixes applied,
 * and `corrections` lists them (ADR-0054).
 */
type Status =
  | { kind: 'idle' }
  | { kind: 'analyzing'; fileName: string }
  | { kind: 'error'; message: string }
  | { kind: 'recording'; chart: ChartMessage | null }
  | {
      kind: 'ready'
      analysis: Analysis | null
      committedUntil: number | null
      coverage: string | null
      fileToPick: string | null
      corrections: readonly Correction[]
    }

const messageOf = (error: unknown) => (error instanceof Error ? error.message : String(error))

const coverage = (chart: ChartMessage | null) => {
  const end = chart?.analysis.chord_events.at(-1)?.end_time
  return end === undefined
    ? 'No chords arrived before the recording ended.'
    : `The chart covers the first ${Math.round(end)} s.`
}

/** The song a finished recording becomes: its final chart, or else its last live one. */
const recorded = (previous: Status, analysis: Analysis | null): Status => {
  if (analysis) {
    return {
      kind: 'ready',
      analysis,
      committedUntil: null,
      coverage: null,
      fileToPick: null,
      corrections: [],
    }
  }
  const chart = previous.kind === 'recording' ? previous.chart : null
  return {
    kind: 'ready',
    analysis: chart?.analysis ?? null,
    committedUntil: chart?.committed_until ?? null,
    coverage: coverage(chart),
    fileToPick: null,
    corrections: [],
  }
}

/** A saved song, opened, fixed or unfixed: its chart with the fixes applied. */
const opened = (song: OpenedSong, fileToPick: string | null): Status => ({
  kind: 'ready',
  analysis: song.analysis,
  committedUntil: null,
  coverage: null,
  fileToPick,
  corrections: song.corrections,
})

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
  const serverStatus = useServerStatus()
  const serverOnline = serverStatus !== 'offline'
  const [songs, setSongs] = useState<SongListing[]>([])
  // The recording just saved, offered for Discard until another song replaces it.
  const [recordedId, setRecordedId] = useState<string | null>(null)
  // The song whose title is being edited in the list (ADR-0053).
  const [renamingId, setRenamingId] = useState<string | null>(null)

  // The song list folds away while there's a song, and comes back without one (ADR-0066).
  const [listOpen, setListOpen] = useState(true)
  const hasSong = status.kind !== 'idle' && status.kind !== 'error'
  const [hadSong, setHadSong] = useState(hasSong)
  if (hasSong !== hadSong) {
    setHadSong(hasSong)
    setListOpen(!hasSong)
  }

  // A failed listing keeps the last list: the offline line already says why (ADR-0044).
  const refreshSongs = useCallback(() => {
    listSongs().then(setSongs, () => {})
  }, [])
  useEffect(() => {
    if (serverOnline) refreshSongs()
  }, [serverOnline, refreshSongs])

  const replaceSong = (url: string | null) => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setAudioUrl(url)
    setCurrentTime(0)
    setLoop(null)
    setListOpen(false)
  }

  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    replaceSong(URL.createObjectURL(file))
    setRecordedId(null)
    setStatus({ kind: 'analyzing', fileName: file.name })
    // A recording started meanwhile replaces the file, so its result is dropped.
    const settle = (next: Status) =>
      setStatus((previous) => (previous.kind === 'analyzing' ? next : previous))
    try {
      const analysis = await analyzeFile(file)
      // The file may have been saved and fixed before: fetch its fixes to mark them.
      settle(opened(await openSong(analysis.song_id), null))
      refreshSongs()
    } catch (error) {
      settle({ kind: 'error', message: messageOf(error) })
    }
  }

  const onRecording = (update: RecordingUpdate) => {
    if (update.kind === 'started') {
      replaceSong(null)
      setRecordedId(null)
      setStatus({ kind: 'recording', chart: null })
    } else if (update.kind === 'progress') {
      setCurrentTime(update.seconds)
    } else if (update.kind === 'chart') {
      setStatus({ kind: 'recording', chart: update.chart })
    } else {
      replaceSong(update.url)
      setStatus((previous) => recorded(previous, update.analysis))
      // Only a recording with a final chart was saved (ADR-0052).
      if (update.analysis) {
        setRecordedId(update.analysis.song_id)
        refreshSongs()
      }
    }
  }

  const openFromList = async ({ song }: SongListing) => {
    setRecordedId(null)
    try {
      const saved = await openSong(songId(song))
      const mic = saved.source === 'mic'
      replaceSong(mic ? songAudioUrl(songId(song)) : null)
      setStatus(opened(saved, mic ? null : song.title))
    } catch (error) {
      setStatus({ kind: 'error', message: messageOf(error) })
    }
  }

  const removeSong = async (id: string) => {
    try {
      await deleteSong(id)
    } catch (error) {
      setStatus({ kind: 'error', message: messageOf(error) })
      return
    }
    if (status.kind === 'ready' && status.analysis?.song_id === id) {
      replaceSong(null)
      setStatus({ kind: 'idle' })
    }
    if (recordedId === id) setRecordedId(null)
    refreshSongs()
  }

  // A refusal rejects, so the list keeps the box open with the reason.
  const rename = async ({ song }: SongListing, title: string) => {
    await renameSong(songId(song), title)
    setRenamingId(null)
    refreshSongs()
  }

  // Only a saved song's final chart can be fixed; the loop stays on the fixed span.
  const showFixed = async (request: Promise<OpenedSong>) => {
    const song = await request
    setStatus((previous) =>
      previous.kind === 'ready' ? opened(song, previous.fileToPick) : previous,
    )
  }
  const fixesFor = (id: string, corrections: readonly Correction[]): Fixes => ({
    corrections,
    onFix: (chord, root, quality) =>
      showFixed(
        fixChord(id, {
          start_time: chord.start_time,
          end_time: chord.end_time,
          root_pitch_class: root,
          quality,
        }),
      ),
    onUndo: (fix) => showFixed(undoFix(id, correctionId(fix))),
  })
  const fixes =
    status.kind === 'ready' && status.analysis && status.committedUntil === null
      ? fixesFor(status.analysis.song_id, status.corrections)
      : null

  const chart = chartOf(status)
  const analysis = chart?.analysis
  const events = !analysis
    ? []
    : view === 'simple'
      ? analysis.simple_chord_events
      : analysis.chord_events
  const labels = !analysis
    ? []
    : view === 'simple'
      ? analysis.simple_chord_labels
      : analysis.chord_labels
  const ready = status.kind === 'ready' && audioUrl !== null
  const openId = status.kind === 'ready' ? (status.analysis?.song_id ?? null) : null
  const openTitle = songs.find(({ song }) => songId(song) === openId)?.song.title
  const busy = status.kind === 'analyzing' || status.kind === 'recording'
  const justSaved =
    recordedId !== null &&
    recordedId === openId &&
    songs.some(({ song }) => songId(song) === recordedId)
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
          aria-label="Choose an audio file"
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
        {serverStatus === 'outdated' && (
          <span className="server-offline" role="status">
            The server is running older code than this page. Restart it (<code>make serve</code>)
            and reload.
          </span>
        )}
      </div>
      {/* Always there: screen readers can miss a live region that arrives with its text. */}
      <div role="status">
        {status.kind === 'analyzing' && <p>Analyzing {status.fileName}…</p>}
      </div>
      {status.kind === 'error' && (
        <p className="error" role="alert">
          {status.message}
        </p>
      )}
      <SongList
        songs={songs}
        openId={openId}
        disabled={busy || !serverOnline}
        open={listOpen}
        onToggle={setListOpen}
        onOpen={openFromList}
        onDelete={({ song }) => removeSong(songId(song))}
        renamingId={renamingId}
        onRenameStart={({ song }) => setRenamingId(songId(song))}
        onRenameCancel={() => setRenamingId(null)}
        onRename={rename}
      />
      {status.kind === 'ready' && status.coverage && (
        <p className="error" role="alert">
          {status.coverage}
        </p>
      )}
      {openTitle && <h2 className="open-song">{openTitle}</h2>}
      {justSaved && (
        <p className="saved-note">
          Saved to your songs.{' '}
          <button
            type="button"
            onClick={() => {
              setListOpen(true)
              setRenamingId(recordedId)
            }}
          >
            Rename
          </button>{' '}
          <button type="button" onClick={() => removeSong(recordedId)}>
            Discard
          </button>
        </p>
      )}
      {status.kind === 'ready' && status.fileToPick && (
        <p className="pick-file">
          <label>
            Pick the file <strong>{status.fileToPick}</strong> to play along:{' '}
            <input type="file" accept="audio/*" onChange={onFile} disabled={!serverOnline} />
          </label>
        </p>
      )}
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
      {chart && (status.kind === 'ready' || status.kind === 'recording') && (
        <ChordPanel
          events={events}
          sections={analysis?.sections ?? []}
          keys={analysis?.keys ?? []}
          labels={labels}
          patterns={analysis?.patterns ?? []}
          committedUntil={chart.committedUntil}
          currentTime={currentTime}
          view={view}
          onViewChange={setView}
          practice={
            ready
              ? { loop, onLoopChange: setLoop, onLoopPicked: pickLoop, playbackRate: speed }
              : null
          }
          fixes={fixes}
        />
      )}
    </main>
  )
}
