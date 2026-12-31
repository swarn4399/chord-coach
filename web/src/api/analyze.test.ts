import { afterEach, expect, it, vi } from 'vitest'
import { analyzeFile } from './analyze'

const answer = (body: string, status: number) =>
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(body, { status })),
  )

afterEach(() => vi.unstubAllGlobals())

it('passes on why the server refused a file', async () => {
  answer(JSON.stringify({ detail: "Couldn't read notes.txt as audio." }), 422)
  await expect(analyzeFile(new File(['x'], 'notes.txt'))).rejects.toThrow(
    /^Couldn't read notes.txt as audio.$/,
  )
})

it('says something went wrong when the server breaks, without its raw answer', async () => {
  answer('Internal Server Error', 500)
  await expect(analyzeFile(new File(['x'], 'song.mp3'))).rejects.toThrow(
    /^Something went wrong while analyzing this song. The server window shows the details.$/,
  )
})
