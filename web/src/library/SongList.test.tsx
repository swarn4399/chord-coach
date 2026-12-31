// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { sampleSongListing } from '../api/generated-fixtures'
import type { SongListing } from '../api/generated-types'
import { SongList } from './SongList'

const recording: SongListing = {
  song: { ...sampleSongListing.song, id: 'rec', title: 'Recording 20 Dec 2026, 14:05', duration_seconds: 65 },
  source: 'mic',
}
const upload: SongListing = {
  song: { ...sampleSongListing.song, id: 'up', title: 'let_it_be', duration_seconds: 243.4 },
  source: 'file',
}

const show = (props: Partial<Parameters<typeof SongList>[0]> = {}) => {
  const handlers = {
    onOpen: vi.fn(),
    onDelete: vi.fn(),
    onRenameStart: vi.fn(),
    onRenameCancel: vi.fn(),
    onRename: vi.fn(async () => {}),
    onToggle: vi.fn(),
  }
  render(
    <SongList
      songs={[recording, upload]}
      openId={null}
      disabled={false}
      renamingId={null}
      open
      {...handlers}
      {...props}
    />,
  )
  return handlers
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('SongList', () => {
  it('shows each song’s title, length and source, in the order given', () => {
    show()

    const rows = within(screen.getByRole('region', { name: 'Your songs' })).getAllByRole('listitem')
    expect(rows.map((row) => row.textContent)).toEqual([
      expect.stringMatching(/^Recording 20 Dec 2026, 14:05.*1:05mic/),
      expect.stringMatching(/^let_it_be.*4:03file/),
    ])
  })

  it('folds to a line with the number of songs, and says when it’s unfolded', async () => {
    const { onToggle } = show({ open: false })

    expect(screen.getByRole('group').hasAttribute('open')).toBe(false)
    await act(async () => fireEvent.click(screen.getByText('Your songs (2)')))

    expect(onToggle).toHaveBeenCalledWith(true)
  })

  it('says how to add a song when there are none', () => {
    show({ songs: [] })

    expect(screen.getByText('No songs yet: load a file or record one.')).toBeTruthy()
  })

  it('opens a song from its title', () => {
    const { onOpen } = show()

    fireEvent.click(screen.getByRole('button', { name: 'let_it_be' }))

    expect(onOpen).toHaveBeenCalledWith(upload)
  })

  it('marks the open song', () => {
    show({ openId: 'up' })

    expect(screen.getByRole('button', { name: 'let_it_be' }).getAttribute('aria-current')).toBe('true')
    expect(screen.getByRole('button', { name: recording.song.title }).getAttribute('aria-current')).toBeNull()
  })

  it('deletes only after the user confirms', () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true)
    const { onDelete } = show()
    const deleteButton = screen.getByRole('button', { name: 'Delete let_it_be' })

    fireEvent.click(deleteButton)
    expect(onDelete).not.toHaveBeenCalled()
    fireEvent.click(deleteButton)

    expect(confirm).toHaveBeenCalledWith('Delete “let_it_be”?')
    expect(onDelete).toHaveBeenCalledWith(upload)
  })

  it('can’t open or delete while busy', () => {
    show({ disabled: true })

    for (const button of screen.getAllByRole('button')) {
      expect((button as HTMLButtonElement).disabled).toBe(true)
    }
  })
})

describe('SongList renaming (ADR-0053)', () => {
  const box = () => screen.getByLabelText(`New title for ${recording.song.title}`) as HTMLInputElement

  it('starts renaming from a song’s Rename button', () => {
    const { onRenameStart } = show()

    fireEvent.click(screen.getByRole('button', { name: `Rename ${recording.song.title}` }))

    expect(onRenameStart).toHaveBeenCalledWith(recording)
  })

  it('shows the title in a box, selected, with the row’s other buttons waiting', () => {
    show({ renamingId: 'rec' })

    expect(box().value).toBe(recording.song.title)
    expect(document.activeElement).toBe(box())
    expect(box().selectionEnd! - box().selectionStart!).toBe(recording.song.title.length)
    expect(box().maxLength).toBe(200)
    for (const name of [`Rename ${recording.song.title}`, `Delete ${recording.song.title}`]) {
      expect((screen.getByRole('button', { name }) as HTMLButtonElement).disabled).toBe(true)
    }
  })

  it('saves the typed title on Enter', async () => {
    const { onRename } = show({ renamingId: 'rec' })

    fireEvent.change(box(), { target: { value: 'Help!, take 2' } })
    await act(async () => fireEvent.keyDown(box(), { key: 'Enter' }))

    expect(onRename).toHaveBeenCalledWith(recording, 'Help!, take 2')
  })

  it('cancels on Esc or clicking away', () => {
    const { onRenameCancel, onRename } = show({ renamingId: 'rec' })

    fireEvent.keyDown(box(), { key: 'Escape' })
    fireEvent.blur(box())

    expect(onRenameCancel).toHaveBeenCalledTimes(2)
    expect(onRename).not.toHaveBeenCalled()
  })

  it('keeps a refused title in the box, with the reason', async () => {
    show({
      renamingId: 'rec',
      onRename: vi.fn(async () => {
        throw new Error("A song called 'let_it_be' already exists")
      }),
    })

    fireEvent.change(box(), { target: { value: 'let_it_be' } })
    await act(async () => fireEvent.keyDown(box(), { key: 'Enter' }))

    expect(screen.getByText("A song called 'let_it_be' already exists")).toBeTruthy()
    expect(box().value).toBe('let_it_be')
  })
})
