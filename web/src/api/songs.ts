// The song library on the server: every analysed song is saved there (ADR-0052).
import type { OpenedSong, Song, SongListing } from './generated-types'

/**
 * A saved song's id. The generated `Song` type leaves `id` optional, as it has a default
 * when a Song is built, but the server always sends it.
 */
export const songId = (song: Song): string => song.id ?? ''

const songUrl = (id: string) => `/songs/${encodeURIComponent(id)}`

async function ok(response: Response, doing: string): Promise<Response> {
  if (!response.ok) throw new Error(`${doing} failed (${response.status}): ${await response.text()}`)
  return response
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

export async function deleteSong(id: string): Promise<void> {
  await ok(await fetch(songUrl(id), { method: 'DELETE' }), 'Deleting the song')
}

/** Where the player streams a mic recording's saved audio from. */
export const songAudioUrl = (id: string) => `${songUrl(id)}/audio`
