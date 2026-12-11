import type { Analysis } from './generated-types'

/** Uploads an audio file to POST /analyze and returns its Detailed chord chart. */
export async function analyzeFile(file: File): Promise<Analysis> {
  const body = new FormData()
  body.append('file', file)
  const response = await fetch('/analyze', { method: 'POST', body })
  if (!response.ok) {
    throw new Error(`Analysis failed (${response.status}): ${await response.text()}`)
  }
  return (await response.json()) as Analysis
}
