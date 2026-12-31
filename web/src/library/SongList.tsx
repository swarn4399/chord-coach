import { useState, type KeyboardEvent } from 'react'
import type { SongListing } from '../api/generated-types'
import { clock } from '../clock'

/** The library's limit (`repo.MAX_TITLE_LENGTH`), repeated so the box stops there. */
const MAX_TITLE_LENGTH = 200

type SongListProps = {
  songs: SongListing[]
  /** The song on the page, highlighted in the list. */
  openId: string | null
  /** Opening, renaming and deleting wait while a song is analysed or recorded. */
  disabled: boolean
  /** Unfolded; folded, only its heading shows (ADR-0066). */
  open: boolean
  onToggle: (open: boolean) => void
  onOpen: (listing: SongListing) => void
  onDelete: (listing: SongListing) => void
  /** The song whose title is being edited, if any. */
  renamingId: string | null
  onRenameStart: (listing: SongListing) => void
  onRenameCancel: () => void
  /** Rejects with the reason a title was refused, shown under the song. */
  onRename: (listing: SongListing, title: string) => Promise<void>
}

type RenameBoxProps = {
  title: string
  onRename: (title: string) => Promise<void>
  onCancel: () => void
}

/**
 * The title as a text box, selected so typing replaces it. Enter saves; Esc or clicking
 * away cancels. A refused title stays in the box, with the reason under it (ADR-0053).
 */
function RenameBox({ title, onRename, onCancel }: RenameBoxProps) {
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const onKeyDown = async (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Escape') onCancel()
    if (event.key !== 'Enter' || saving) return
    setSaving(true)
    try {
      await onRename(event.currentTarget.value)
    } catch (refused) {
      setError(refused instanceof Error ? refused.message : String(refused))
      setSaving(false)
    }
  }
  return (
    <span className="rename">
      <input
        aria-label={`New title for ${title}`}
        defaultValue={title}
        maxLength={MAX_TITLE_LENGTH}
        autoFocus
        onFocus={(event) => event.currentTarget.select()}
        onKeyDown={onKeyDown}
        onBlur={() => saving || onCancel()}
      />
      {error && (
        <span className="error" role="alert">
          {error}
        </span>
      )}
    </span>
  )
}

const date = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

/**
 * "Your songs": every saved song, newest first (ADR-0052). Clicking a title opens the
 * song; Rename edits it in place (ADR-0053); Delete asks first, since it can't be undone.
 * It folds to its heading, so a long list doesn't push the chords down (ADR-0066).
 */
export function SongList({
  songs,
  openId,
  disabled,
  open,
  onToggle,
  onOpen,
  onDelete,
  renamingId,
  onRenameStart,
  onRenameCancel,
  onRename,
}: SongListProps) {
  const confirmDelete = (listing: SongListing) => {
    if (window.confirm(`Delete “${listing.song.title}”?`)) onDelete(listing)
  }
  return (
    <section className="song-list" aria-label="Your songs">
      <details open={open} onToggle={(event) => onToggle(event.currentTarget.open)}>
        <summary>
          <h2>Your songs{songs.length > 0 && ` (${songs.length})`}</h2>
        </summary>
        {songs.length === 0 ? (
          <p className="panel-note">No songs yet: load a file or record one.</p>
        ) : (
          <ul>
            {songs.map((listing) => {
              const renaming = listing.song.id === renamingId
              return (
                <li key={listing.song.id} className={listing.song.id === openId ? 'open' : undefined}>
                  {renaming ? (
                    <RenameBox
                      title={listing.song.title}
                      onRename={(title) => onRename(listing, title)}
                      onCancel={onRenameCancel}
                    />
                  ) : (
                    <button
                      type="button"
                      className="song-title"
                      aria-current={listing.song.id === openId ? 'true' : undefined}
                      disabled={disabled}
                      onClick={() => onOpen(listing)}
                    >
                      {listing.song.title}
                    </button>
                  )}
                  <span>{date(listing.song.created_at)}</span>
                  <span>{clock(Math.round(listing.song.duration_seconds))}</span>
                  <span className="source-tag">{listing.source}</span>
                  <button
                    type="button"
                    aria-label={`Rename ${listing.song.title}`}
                    disabled={disabled || renaming}
                    onClick={() => onRenameStart(listing)}
                  >
                    Rename
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete ${listing.song.title}`}
                    disabled={disabled || renaming}
                    onClick={() => confirmDelete(listing)}
                  >
                    Delete
                  </button>
                </li>
              )
            })}
          </ul>
        )}
      </details>
    </section>
  )
}
