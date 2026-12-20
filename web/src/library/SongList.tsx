import type { SongListing } from '../api/generated-types'

type SongListProps = {
  songs: SongListing[]
  /** The song on the page, highlighted in the list. */
  openId: string | null
  /** Opening and deleting wait while a song is being analysed or recorded. */
  disabled: boolean
  onOpen: (listing: SongListing) => void
  onDelete: (listing: SongListing) => void
}

const length = (seconds: number) => {
  const whole = Math.round(seconds)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

const date = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

/**
 * "Your songs": every saved song, newest first (ADR-0052). Clicking a title opens the
 * song; Delete asks first, since it can't be undone.
 */
export function SongList({ songs, openId, disabled, onOpen, onDelete }: SongListProps) {
  const confirmDelete = (listing: SongListing) => {
    if (window.confirm(`Delete “${listing.song.title}”?`)) onDelete(listing)
  }
  return (
    <section className="song-list" aria-label="Your songs">
      <h2>Your songs</h2>
      {songs.length === 0 ? (
        <p className="panel-note">No songs yet: load a file or record one.</p>
      ) : (
        <ul>
          {songs.map((listing) => (
            <li key={listing.song.id} className={listing.song.id === openId ? 'open' : undefined}>
              <button
                type="button"
                className="song-title"
                aria-current={listing.song.id === openId ? 'true' : undefined}
                disabled={disabled}
                onClick={() => onOpen(listing)}
              >
                {listing.song.title}
              </button>
              <span>{date(listing.song.created_at)}</span>
              <span>{length(listing.song.duration_seconds)}</span>
              <span className="source-tag">{listing.source}</span>
              <button
                type="button"
                aria-label={`Delete ${listing.song.title}`}
                disabled={disabled}
                onClick={() => confirmDelete(listing)}
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
