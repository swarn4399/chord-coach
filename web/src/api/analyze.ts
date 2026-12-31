import type { Analysis } from './generated-types'

/**
 * Uploads an audio file to POST /analyze and returns its Detailed chord chart. Rejects with
 * a message for the user: the server's reason for refusing a file, or that it broke (ADR-0066).
 */
export async function analyzeFile(file: File): Promise<Analysis> {
  const body = new FormData()
  body.append('file', file)
  const response = await fetch('/analyze', { method: 'POST', body })
  if (!response.ok) {
    const { detail } = (await response.json().catch(() => ({}))) as { detail?: unknown }
    throw new Error(
      typeof detail === 'string'
        ? detail
        : 'Something went wrong while analyzing this song. The server window shows the details.',
    )
  }
  return (await response.json()) as Analysis
}
