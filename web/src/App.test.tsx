// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import {
  sampleAnalysis,
  sampleChartMessage,
  sampleSong,
  sampleSongListing,
} from './api/generated-fixtures'
import type { ChartMessage, Correction, FixChord, OpenedSong, SongListing } from './api/generated-types'
import { useServerStatus } from './api/health'
import { startMic, type MicCapture } from './capture/mic'
import {
  CONNECTION_LOST,
  openRecordingStream,
  UNREACHABLE,
  type FinalChart,
  type RecordingStream,
} from './capture/stream'

// The real mic module loads an AudioWorklet, which jsdom can't.
vi.mock('./capture/mic', () => ({ startMic: vi.fn() }))
// Its timing is health.test.ts's; here each test says whether the server is up.
vi.mock('./api/health', () => ({ useServerStatus: vi.fn() }))
vi.mock('./capture/stream', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./capture/stream')>()),
  openRecordingStream: vi.fn(),
}))

/** The saved songs `GET /songs` answers with; tests change it to fill the list. */
let savedSongs: SongListing[]

/** The fixes the server holds; it applies them to the sample chart (ADR-0054). */
let fixes: Correction[]

const openedSong = (id: string): OpenedSong => {
  const listing = savedSongs.find(({ song }) => `/songs/${song.id}` === id)
  const fixed = (event: (typeof sampleAnalysis.chord_events)[number]) =>
    fixes.find(({ corrected }) => corrected.start_time === event.start_time)?.corrected ?? event
  return {
    song: listing?.song ?? sampleSong,
    source: listing?.source ?? 'file',
    analysis: {
      ...sampleAnalysis,
      song_id: listing?.song.id ?? sampleAnalysis.song_id,
      chord_events: sampleAnalysis.chord_events.map(fixed),
      // The real server reads the fixed chords again (ADR-0059); this one can't, so it
      // sends a fixed chart without labels rather than labels for the old chords.
      ...(fixes.length > 0 && { chord_labels: [], simple_chord_labels: [] }),
    },
    corrections: fixes,
  }
}

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })

/** The server: `/analyze` answers with the sample chart, `/songs` lists `savedSongs`,
 * `/songs/<id>` opens one (an upload not listed is the sample song), and fixes go to
 * `/songs/<id>/corrections`. */
const fakeServer = vi.fn(async (url: string, init?: RequestInit) => {
  const [songUrl, fixPath] = url.split('/corrections')
  if (fixPath !== undefined) {
    if (init?.method === 'DELETE') {
      fixes = []
    } else {
      const fix = JSON.parse(init?.body as string) as FixChord
      const original = sampleAnalysis.chord_events.find((e) => e.start_time === fix.start_time)
      if (!original) throw new Error('no chord at the fix')
      fixes = [
        {
          id: 'fix-1',
          analysis_id: sampleAnalysis.id ?? '',
          original,
          corrected: { ...original, ...fix, id: 'fix-1', alternatives: [] },
          created_at: '2026-12-21T12:00:00Z',
        },
      ]
    }
    return json(openedSong(songUrl))
  }
  if (init?.method === 'PATCH') {
    const { title } = JSON.parse(init.body as string) as { title: string }
    savedSongs = savedSongs.map((listing) =>
      `/songs/${listing.song.id}` === url ? { ...listing, song: { ...listing.song, title } } : listing,
    )
    return new Response(JSON.stringify(savedSongs.find(({ song }) => song.title === title)))
  }
  if (init?.method === 'DELETE') {
    savedSongs = savedSongs.filter(({ song }) => `/songs/${song.id}` !== url)
    return new Response(null, { status: 204 })
  }
  if (url === '/songs') return json(savedSongs)
  if (url === '/analyze') return json(sampleAnalysis)
  return json(openedSong(url))
})

// Task 2.7's gate: where each group of controls sits (ADR-0038).
beforeEach(() => {
  savedSongs = []
  fixes = []
  vi.stubGlobal('fetch', fakeServer)
  URL.createObjectURL = () => 'blob:song'
  vi.mocked(useServerStatus).mockReturnValue('online')
  URL.revokeObjectURL = () => {}
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const loadSong = async () => {
  const { container } = render(<App />)
  const input = container.querySelector('input[type="file"]')
  if (!input) throw new Error('no file input')
  fireEvent.change(input, { target: { files: [new File(['x'], 'song.mp3')] } })
  return { container, chords: await screen.findByRole('region', { name: 'Chords' }) }
}

const comesBefore = (first: Element, second: Element) =>
  (first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0

describe('App layout', () => {
  it('puts the Record button beside the file picker', () => {
    const { container } = render(<App />)
    const sources = container.querySelector('input[type="file"]')?.parentElement
    expect(sources?.contains(screen.getByRole('button', { name: 'Record' }))).toBe(true)
  })

  it('puts the audio player and speed buttons together in the playback row', async () => {
    const { container } = await loadSong()

    const playback = screen.getByRole('region', { name: 'Playback' })
    expect(playback.contains(container.querySelector('audio'))).toBe(true)
    expect(within(playback).getByRole('group', { name: 'Speed' })).toBeTruthy()
    expect(within(playback).queryByRole('group', { name: 'Chord view' })).toBeNull()
  })

  it('orders the chord panel: view toggle, look-ahead, timeline, loop buttons', async () => {
    const { chords } = await loadSong()

    const panel = within(chords)
    const inOrder = [
      panel.getByRole('group', { name: 'Chord view' }),
      panel.getByLabelText('Now playing'),
      chords.querySelector('.timeline'),
      panel.getByRole('button', { name: 'Set A' }),
    ]
    expect(inOrder.every((element) => element !== null)).toBe(true)
    for (let i = 1; i < inOrder.length; i += 1) {
      expect(comesBefore(inOrder[i - 1] as Element, inOrder[i] as Element)).toBe(true)
    }
    expect(comesBefore(screen.getByRole('region', { name: 'Playback' }), chords)).toBe(true)
  })
})

describe('App messages (ADR-0066)', () => {
  const pick = (name: string) =>
    fireEvent.change(screen.getByLabelText('Choose an audio file'), {
      target: { files: [new File(['x'], name)] },
    })

  it('announces the file being analyzed', async () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<App />)
    const status = screen.getAllByRole('status')
    pick('let_it_be.mp3')
    // The live region was there before its message, or screen readers may miss it.
    expect(status.some((region) => region.textContent === 'Analyzing let_it_be.mp3…')).toBe(true)
  })

  it('shows and announces why a file was refused, as the server words it', async () => {
    const detail = "Couldn't read notes.txt as audio. Try an MP3 or WAV file."
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) =>
        url === '/songs' ? json([]) : new Response(JSON.stringify({ detail }), { status: 422 }),
      ),
    )
    render(<App />)
    pick('notes.txt')
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toBe(detail)
    // Under a long list it would be off the screen.
    expect(comesBefore(alert, screen.getByRole('region', { name: 'Your songs' }))).toBe(true)
  })
})

describe('App with a recording (ADR-0043)', () => {
  let sendChunk: (samples: Float32Array<ArrayBuffer>) => void
  let pushChart: (chart: ChartMessage) => void
  let failStream: (message: string) => void
  let finishStop: (final: FinalChart) => void

  beforeEach(() => {
    vi.mocked(startMic).mockImplementation(async (onChunk) => {
      sendChunk = onChunk
      return { stop: async () => {} } as unknown as MicCapture
    })
    vi.mocked(openRecordingStream).mockImplementation(async (onFailure, onChart) => {
      failStream = onFailure
      pushChart = onChart
      const stream = {
        send: () => {},
        stop: () => new Promise<FinalChart>((resolve) => (finishStop = resolve)),
        close: () => {},
      }
      return stream as unknown as RecordingStream
    })
  })

  const fileInput = () => document.querySelector('input[type="file"]') as HTMLInputElement
  const record = () =>
    act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
  const stop = () =>
    act(async () => fireEvent.click(screen.getByRole('button', { name: 'Stop' })))

  it('keeps the loaded song when Record fails to start', async () => {
    vi.mocked(openRecordingStream).mockRejectedValue(new Error(UNREACHABLE))
    await loadSong()
    await record()

    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
    expect(screen.getByLabelText('Now playing')).toBeTruthy()
  })

  it('replaces the song with the live chart while recording', async () => {
    await loadSong()
    await record()

    const chords = screen.getByRole('region', { name: 'Chords' })
    expect(screen.queryByRole('region', { name: 'Playback' })).toBeNull()
    expect(within(chords).getByRole('group', { name: 'Chord view' })).toBeTruthy()
    expect(within(chords).queryByLabelText('Now playing')).toBeNull()
    expect(within(chords).getByText('First chords in a few seconds…')).toBeTruthy()
    expect(fileInput().disabled).toBe(true)

    act(() => sendChunk(new Float32Array(2205)))
    act(() => pushChart(sampleChartMessage))
    expect(within(chords).getByRole('button', { name: 'Am7' })).toBeTruthy()
    expect(within(chords).queryByText('First chords in a few seconds…')).toBeNull()
  })

  it('makes the finished recording the song, with its final chart', async () => {
    render(<App />)
    await record()
    act(() => pushChart(sampleChartMessage))
    await stop()
    expect(fileInput().disabled).toBe(true) // still stopping
    await act(async () => finishStop({ samples: 2205, analysis: sampleAnalysis }))

    const playback = screen.getByRole('region', { name: 'Playback' })
    expect(playback.querySelector('audio')?.getAttribute('src')).toBe('blob:song')
    expect(screen.getByLabelText('Now playing')).toBeTruthy()
    expect(screen.queryByText(/Dashed chords/)).toBeNull()
    expect(fileInput().disabled).toBe(false)
  })

  it('keeps the last live chart when the server fails, saying how much it covers', async () => {
    render(<App />)
    await record()
    act(() => pushChart(sampleChartMessage))
    act(() => failStream(CONNECTION_LOST))

    expect(screen.getByText(CONNECTION_LOST)).toBeTruthy()
    expect(screen.getByText('The chart covers the first 2 s.')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Am7' })).toBeTruthy()
  })

  it('keeps the recording playable when the server fails before any chart', async () => {
    render(<App />)
    await record()
    act(() => failStream(CONNECTION_LOST))

    expect(screen.getByText('No chords arrived before the recording ended.')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
  })
})

describe('App with an outdated server (ADR-0056)', () => {
  it('asks for a restart and keeps the page usable', () => {
    vi.mocked(useServerStatus).mockReturnValue('outdated')
    const { container } = render(<App />)

    expect(document.querySelector('.server-offline')?.textContent).toBe(
      'The server is running older code than this page. Restart it (make serve) and reload.',
    )
    expect((container.querySelector('input[type="file"]') as HTMLInputElement).disabled).toBe(false)
  })
})

describe('App with the server offline (ADR-0044)', () => {
  const offline = 'Analysis server offline — start it with make serve'
  const setServerOnline = (online: boolean) =>
    vi.mocked(useServerStatus).mockReturnValue(online ? 'online' : 'offline')
  const offlineLine = () => document.querySelector('.server-offline')

  it('says so and disables loading a file and recording', () => {
    setServerOnline(false)
    const { container } = render(<App />)

    expect(offlineLine()?.textContent).toBe(offline)
    expect((container.querySelector('input[type="file"]') as HTMLInputElement).disabled).toBe(true)
    expect((screen.getByRole('button', { name: 'Record' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('keeps a loaded song playable and loopable', async () => {
    const { container, rerender } = render(<App />)
    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    fireEvent.change(input, { target: { files: [new File(['x'], 'song.mp3')] } })
    await screen.findByRole('region', { name: 'Chords' })
    setServerOnline(false)
    rerender(<App />)

    expect(offlineLine()).not.toBeNull()

    expect(screen.getByRole('region', { name: 'Playback' })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Set A' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('clears the line and the lost-connection message when the server is back', async () => {
    vi.mocked(startMic).mockImplementation(async () => ({ stop: async () => {} }) as unknown as MicCapture)
    let failStream: (message: string) => void = () => {}
    vi.mocked(openRecordingStream).mockImplementation(async (onFailure) => {
      failStream = onFailure
      return { send: () => {}, stop: async () => ({}), close: () => {} } as unknown as RecordingStream
    })
    const { rerender } = render(<App />)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
    act(() => failStream(CONNECTION_LOST))
    setServerOnline(false)
    rerender(<App />)
    expect(offlineLine()?.textContent).toBe(offline)

    setServerOnline(true)
    rerender(<App />)
    expect(offlineLine()).toBeNull()
    expect(screen.queryByText(CONNECTION_LOST)).toBeNull()
    expect(screen.getByText('No chords arrived before the recording ended.')).toBeTruthy()
  })
})

describe('App sections (ADR-0046)', () => {
  it('loops a clicked section and moves playback to its start', async () => {
    const { container, chords } = await loadSong()
    const audio = container.querySelector('audio') as HTMLAudioElement
    audio.currentTime = 1.5

    fireEvent.click(within(chords).getByRole('button', { name: 'Section A' }))

    expect(within(chords).getByLabelText('Loop').textContent).toBe('Loop 0:00.0 – 0:02.3')
    expect(audio.currentTime).toBeCloseTo(0, 2)
  })
})

describe('App with the song library (ADR-0052)', () => {
  const recording: SongListing = {
    song: { ...sampleSongListing.song, id: 'rec', title: 'Recording 20 Dec 2026, 14:05' },
    source: 'mic',
  }
  const upload: SongListing = {
    song: { ...sampleSongListing.song, id: 'up', title: 'let_it_be' },
    source: 'file',
  }
  const list = () => screen.getByRole('region', { name: 'Your songs' })

  beforeEach(() => {
    savedSongs = [recording, upload]
  })

  it('lists the saved songs under the controls', async () => {
    const { container } = render(<App />)

    await within(list()).findByRole('button', { name: 'let_it_be' })
    const sources = container.querySelector('.sources') as Element
    expect(comesBefore(sources, list())).toBe(true)
  })

  it('opens a saved recording with its audio', async () => {
    const { container } = render(<App />)

    fireEvent.click(await within(list()).findByRole('button', { name: recording.song.title }))

    await screen.findByRole('region', { name: 'Playback' })
    expect(container.querySelector('audio')?.getAttribute('src')).toBe('/songs/rec/audio')
    expect(screen.getByLabelText('Now playing')).toBeTruthy()
    expect(
      within(list()).getByRole('button', { name: recording.song.title }).getAttribute('aria-current'),
    ).toBe('true')
  })

  const folded = () => !within(list()).getByRole('group').hasAttribute('open')
  const unfold = () => act(async () => fireEvent.click(within(list()).getByText(/^Your songs/)))

  it('folds the list once a song opens, and names the song above the player', async () => {
    render(<App />)
    await within(list()).findByRole('button', { name: 'let_it_be' })
    expect(folded()).toBe(false)

    fireEvent.click(within(list()).getByRole('button', { name: recording.song.title }))

    expect(await screen.findByRole('heading', { name: recording.song.title })).toBeTruthy()
    expect(folded()).toBe(true)
  })

  it('folds the list again when another song is picked from it', async () => {
    render(<App />)
    fireEvent.click(await within(list()).findByRole('button', { name: recording.song.title }))
    await screen.findByRole('heading', { name: recording.song.title })
    await unfold()
    expect(folded()).toBe(false)

    fireEvent.click(within(list()).getByRole('button', { name: 'let_it_be' }))

    await screen.findByRole('heading', { name: 'let_it_be' })
    expect(folded()).toBe(true)
  })

  it('folds the list while recording', async () => {
    vi.mocked(startMic).mockResolvedValue({ stop: async () => {} } as unknown as MicCapture)
    vi.mocked(openRecordingStream).mockResolvedValue({
      close: () => {},
    } as unknown as RecordingStream)
    render(<App />)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
    expect(folded()).toBe(true)
  })

  it('opens a saved upload as a chart, asking for its file to play along', async () => {
    render(<App />)

    fireEvent.click(await within(list()).findByRole('button', { name: 'let_it_be' }))

    const chords = await screen.findByRole('region', { name: 'Chords' })
    expect(within(chords).getByRole('button', { name: 'Am7' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Playback' })).toBeNull()
    expect(screen.getByLabelText(/Pick the file let_it_be to play along/)).toBeTruthy()
  })

  it('plays the upload once its file is picked again', async () => {
    render(<App />)
    fireEvent.click(await within(list()).findByRole('button', { name: 'let_it_be' }))
    const pick = await screen.findByLabelText(/Pick the file let_it_be/)

    fireEvent.change(pick, { target: { files: [new File(['x'], 'let_it_be.mp3')] } })

    await screen.findByRole('region', { name: 'Playback' })
    expect(screen.queryByLabelText(/Pick the file/)).toBeNull()
  })

  it('clears the page when the open song is deleted', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<App />)
    fireEvent.click(await within(list()).findByRole('button', { name: recording.song.title }))
    await screen.findByRole('region', { name: 'Playback' })

    fireEvent.click(within(list()).getByRole('button', { name: `Delete ${recording.song.title}` }))

    await waitFor(() => expect(screen.queryByRole('region', { name: 'Chords' })).toBeNull())
    expect(within(list()).queryByRole('button', { name: recording.song.title })).toBeNull()
    expect(folded()).toBe(false)
    vi.restoreAllMocks()
  })

  const recordAndSave = async () => {
    let finishStop: (final: FinalChart) => void = () => {}
    vi.mocked(startMic).mockImplementation(async () => ({ stop: async () => {} }) as unknown as MicCapture)
    vi.mocked(openRecordingStream).mockImplementation(
      async () =>
        ({
          send: () => {},
          stop: () => new Promise<FinalChart>((resolve) => (finishStop = resolve)),
          close: () => {},
        }) as unknown as RecordingStream,
    )
    render(<App />)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Stop' })))
    savedSongs = [{ ...recording, song: { ...recording.song, id: sampleAnalysis.song_id } }, upload]
    await act(async () => finishStop({ samples: 2205, analysis: sampleAnalysis }))
  }

  it('offers Discard after a recording is saved, which deletes it', async () => {
    await recordAndSave()

    fireEvent.click(await screen.findByRole('button', { name: 'Discard' }))

    await waitFor(() => expect(screen.queryByRole('region', { name: 'Chords' })).toBeNull())
    expect(screen.queryByText(/Saved to your songs/)).toBeNull()
    expect(savedSongs).toEqual([upload])
  })

  it('offers Rename after a recording is saved, opening its title in the list', async () => {
    await recordAndSave()

    fireEvent.click(await screen.findByRole('button', { name: 'Rename' }))

    const box = within(list()).getByLabelText(`New title for ${recording.song.title}`)
    expect(document.activeElement).toBe(box)
    expect(folded()).toBe(false)
  })
})

describe('App renaming a saved song (ADR-0053)', () => {
  const recording: SongListing = {
    song: { ...sampleSongListing.song, id: 'rec', title: 'Recording 20 Dec 2026, 14:05' },
    source: 'mic',
  }
  const list = () => screen.getByRole('region', { name: 'Your songs' })

  beforeEach(() => {
    savedSongs = [recording]
  })

  it('renames a song from the list', async () => {
    render(<App />)
    fireEvent.click(await within(list()).findByRole('button', { name: `Rename ${recording.song.title}` }))
    const box = screen.getByLabelText(`New title for ${recording.song.title}`)

    fireEvent.change(box, { target: { value: 'Help!, take 2' } })
    await act(async () => fireEvent.keyDown(box, { key: 'Enter' }))

    expect(await within(list()).findByRole('button', { name: 'Help!, take 2' })).toBeTruthy()
    expect(screen.queryByLabelText(/New title for/)).toBeNull()
  })
})

describe('App fixing a chord (ADR-0054)', () => {
  const detailed = async () => {
    const loaded = await loadSong()
    fireEvent.click(within(loaded.chords).getByRole('button', { name: 'Detailed' }))
    return loaded
  }
  const block = (chords: HTMLElement, name: string) =>
    within(chords.querySelector('.timeline') as HTMLElement).getByRole('button', { name })

  it('offers Fix chord only once one chord is looped', async () => {
    const { chords } = await detailed()
    const fixButton = () =>
      within(chords).getByRole('button', { name: 'Fix chord' }) as HTMLButtonElement

    expect(fixButton().disabled).toBe(true)
    expect(within(chords).getByText('Click one chord to fix it.')).toBeTruthy()
    fireEvent.click(block(chords, 'Am7'))
    expect(fixButton().disabled).toBe(false)
  })

  it('fixes a chord with a suggestion, marks it and keeps the loop on it', async () => {
    const { chords } = await detailed()
    fireEvent.click(block(chords, 'Am7'))
    fireEvent.click(within(chords).getByRole('button', { name: 'Fix chord' }))

    const panel = within(chords).getByRole('region', { name: 'Fix chord' })
    fireEvent.click(within(panel).getByRole('button', { name: 'C6' }))

    const fixed = await waitFor(() => block(chords, 'C6'))
    expect(fixed.className).toContain('fixed')
    expect(fixed.getAttribute('title')).toBe('Fixed by you (was Am7)')
    expect(within(chords).queryByRole('region', { name: 'Fix chord' })).toBeNull()
    expect(within(chords).getByLabelText('Loop').textContent).toBe('Loop 0:00.0 – 0:02.0')
  })

  it.each([
    ['Esc', () => fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Escape' })],
    ['Cancel', () => fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))],
  ])('closes the panel with %s, back on Fix chord', async (_, close) => {
    const { chords } = await loadSong()
    fireEvent.click(within(chords).getByRole('button', { name: 'Am7' }))
    const open = within(chords).getByRole('button', { name: 'Fix chord' })
    open.focus()
    fireEvent.click(open)
    within(chords).getByRole('button', { name: 'Cancel' }).focus()

    act(() => void close())

    expect(screen.queryByRole('region', { name: 'Fix chord' })).toBeNull()
    expect(document.activeElement).toBe(open)
  })

  it('undoes a fix, bringing back the model’s chord', async () => {
    const { chords } = await detailed()
    fireEvent.click(block(chords, 'Am7'))
    fireEvent.click(within(chords).getByRole('button', { name: 'Fix chord' }))
    fireEvent.click(within(chords).getByRole('button', { name: 'C6' }))
    await waitFor(() => block(chords, 'C6'))

    fireEvent.click(within(chords).getByRole('button', { name: 'Fix chord' }))
    fireEvent.click(within(chords).getByRole('button', { name: 'Undo fix (was Am7)' }))

    expect((await waitFor(() => block(chords, 'Am7'))).className).not.toContain('fixed')
  })

  it('marks the fixes of a file uploaded again', async () => {
    const [original] = sampleAnalysis.chord_events
    fixes = [
      {
        id: 'fix-1',
        analysis_id: 'a1',
        original,
        corrected: { ...original, quality: 'maj7' },
        created_at: '2026-12-21T12:00:00Z',
      },
    ]

    const { chords } = await detailed()

    expect(block(chords, 'Amaj7').className).toContain('fixed')
  })

  it('offers no fixing for a recording kept after the server failed', async () => {
    let failStream: (message: string) => void = () => {}
    let pushChart: (chart: ChartMessage) => void = () => {}
    vi.mocked(startMic).mockImplementation(async () => ({ stop: async () => {} }) as unknown as MicCapture)
    vi.mocked(openRecordingStream).mockImplementation(async (onFailure, onChart) => {
      failStream = onFailure
      pushChart = onChart
      return { send: () => {}, stop: async () => ({}), close: () => {} } as unknown as RecordingStream
    })
    render(<App />)
    await act(async () => fireEvent.click(screen.getByRole('button', { name: 'Record' })))
    act(() => pushChart(sampleChartMessage))
    act(() => failStream(CONNECTION_LOST))

    const chords = await screen.findByRole('region', { name: 'Chords' })
    expect(within(chords).getByRole('button', { name: 'Set A' })).toBeTruthy()
    expect(within(chords).queryByRole('button', { name: 'Fix chord' })).toBeNull()
  })
})
