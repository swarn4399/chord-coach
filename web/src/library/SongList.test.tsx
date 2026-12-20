// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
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
  const handlers = { onOpen: vi.fn(), onDelete: vi.fn() }
  render(<SongList songs={[recording, upload]} openId={null} disabled={false} {...handlers} {...props} />)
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
