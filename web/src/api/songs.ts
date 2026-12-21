// The song library on the server: every analysed song is saved there (ADR-0052).
// Songs can be renamed; titles are unique, ignoring case (ADR-0053). Chords can be fixed;
// the server applies the fixes and sends the song back (ADR-0054).
import type { Correction, FixChord, OpenedSong, Song, SongListing } from './generated-types'

/**
 * A saved song's id. The generated `Song` type leaves `id` optional, as it has a default
 * when a Song is built, but the server always sends it.
 */
export const songId = (song: Song): string => song.id ?? ''

/** A fix's id, which the server always sends, as with `songId`. */
export const correctionId = (correction: Correction): string => correction.id ?? ''

const songUrl = (id: string) => `/songs/${encodeURIComponent(id)}`

async function ok(response: Response, doing: string): Promise<Response> {
  if (!response.ok) throw new Error(`${doing} failed (${response.status}): ${await response.text()}`)
  return response
}

/** Rejects a refused request with the server's reason, ready to show to the user. */
async function refused(response: Response, doing: string): Promise<never> {
  const { detail } = (await response.json().catch(() => ({}))) as { detail?: unknown }
  throw new Error(typeof detail === 'string' ? detail : `${doing} failed (${response.status})`)
}

/** Every saved song, newest first. */
export async function listSongs(): Promise<SongListing[]> {
  const response = await ok(await fetch('/songs'), 'Listing songs')
  return (await response.json()) as SongListing[]
}

/** A saved song with its chart. */
export async function openSong(id: string): Promise<OpenedSong> {
  const response = await ok(await fetch(songUrl(id)), 'Opening the song')
  return (await response.json()) as OpenedSong
}

/**
 * Gives a song a new title. A refusal (a taken or empty title) rejects with the server's
 * reason, ready to show under the song (ADR-0053).
 */
export async function renameSong(id: string, title: string): Promise<SongListing> {
  const response = await fetch(songUrl(id), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  })
  if (!response.ok) return refused(response, 'Renaming')
  return (await response.json()) as SongListing
}

/** Saves a fix, replacing any it overlaps; resolves to the song with its fixes applied. */
export async function fixChord(id: string, fix: FixChord): Promise<OpenedSong> {
  const response = await fetch(`${songUrl(id)}/corrections`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(fix),
  })
  if (!response.ok) return refused(response, 'Fixing the chord')
  return (await response.json()) as OpenedSong
}

/** Undoes a fix; resolves to the song without it. */
export async function undoFix(id: string, fixId: string): Promise<OpenedSong> {
  const response = await fetch(`${songUrl(id)}/corrections/${encodeURIComponent(fixId)}`, {
    method: 'DELETE',
  })
  if (!response.ok) return refused(response, 'Undoing the fix')
  return (await response.json()) as OpenedSong
}

export async function deleteSong(id: string): Promise<void> {
  await ok(await fetch(songUrl(id), { method: 'DELETE' }), 'Deleting the song')
}

/** Where the player streams a mic recording's saved audio from. */
export const songAudioUrl = (id: string) => `${songUrl(id)}/audio`
