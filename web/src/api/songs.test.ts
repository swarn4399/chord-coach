import { afterEach, describe, expect, it, vi } from 'vitest'
import { sampleFixChord, sampleOpenedSong, sampleSongListing } from './generated-fixtures'
import { deleteSong, fixChord, listSongs, openSong, renameSong, songAudioUrl, undoFix } from './songs'

const answer = (body: unknown, status = 200) =>
  vi.fn(async () => new Response(body === null ? null : JSON.stringify(body), { status }))

afterEach(() => vi.unstubAllGlobals())

describe('the songs API', () => {
  it('lists the saved songs', async () => {
    const fetch = answer([sampleSongListing])
    vi.stubGlobal('fetch', fetch)

    expect(await listSongs()).toEqual([sampleSongListing])
    expect(fetch).toHaveBeenCalledWith('/songs')
  })

  it('opens a song by its id', async () => {
    const fetch = answer(sampleOpenedSong)
    vi.stubGlobal('fetch', fetch)

    expect(await openSong('a b')).toEqual(sampleOpenedSong)
    expect(fetch).toHaveBeenCalledWith('/songs/a%20b')
  })

  it('deletes a song', async () => {
    const fetch = answer(null, 204)
    vi.stubGlobal('fetch', fetch)

    await deleteSong('s1')
    expect(fetch).toHaveBeenCalledWith('/songs/s1', { method: 'DELETE' })
  })

  it('renames a song', async () => {
    const fetch = answer(sampleSongListing)
    vi.stubGlobal('fetch', fetch)

    expect(await renameSong('s1', 'Help!')).toEqual(sampleSongListing)
    expect(fetch).toHaveBeenCalledWith('/songs/s1', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: '{"title":"Help!"}',
    })
  })

  it('rejects a refused rename with the server’s reason', async () => {
    vi.stubGlobal('fetch', answer({ detail: "A song called 'Help!' already exists" }, 409))

    await expect(renameSong('s1', 'Help!')).rejects.toThrow("A song called 'Help!' already exists")
  })

  it('fixes a chord and gets the song back', async () => {
    const fetch = answer(sampleOpenedSong)
    vi.stubGlobal('fetch', fetch)

    expect(await fixChord('s1', sampleFixChord)).toEqual(sampleOpenedSong)
    expect(fetch).toHaveBeenCalledWith('/songs/s1/corrections', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(sampleFixChord),
    })
  })

  it('rejects a refused fix with the server’s reason', async () => {
    vi.stubGlobal('fetch', answer({ detail: "unknown chord quality 'minor'" }, 422))

    await expect(fixChord('s1', sampleFixChord)).rejects.toThrow("unknown chord quality 'minor'")
  })

  it('undoes a fix and gets the song back', async () => {
    const fetch = answer(sampleOpenedSong)
    vi.stubGlobal('fetch', fetch)

    expect(await undoFix('s1', 'c 1')).toEqual(sampleOpenedSong)
    expect(fetch).toHaveBeenCalledWith('/songs/s1/corrections/c%201', { method: 'DELETE' })
  })

  it('reports a failed request with its status', async () => {
    vi.stubGlobal('fetch', answer('no song s1', 404))

    await expect(openSong('s1')).rejects.toThrow('Opening the song failed (404)')
  })

  it('points the player at a recording’s audio', () => {
    expect(songAudioUrl('s1')).toBe('/songs/s1/audio')
  })
})
