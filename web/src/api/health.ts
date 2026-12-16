// Whether the analysis server is up, from `GET /health` every few seconds (ADR-0044).
import { useEffect, useState } from 'react'

export const CHECK_INTERVAL_MS = 5000
export const CHECK_TIMEOUT_MS = 2000

/**
 * One check: up only if `/health` answers OK within the timeout. Through Vite's dev proxy
 * a stopped API shows up as an error status, not a network error.
 */
async function serverAnswers(): Promise<boolean> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), CHECK_TIMEOUT_MS)
  try {
    const response = await fetch('/health', { signal: controller.signal })
    return response.ok
  } catch {
    return false
  } finally {
    clearTimeout(timeout)
  }
}

/** Checks now and every 5 s, reporting each answer; returns a function that stops it. */
export function watchServer(onAnswer: (online: boolean) => void): () => void {
  let stopped = false
  const check = async () => {
    const online = await serverAnswers()
    if (!stopped) onAnswer(online)
  }
  void check()
  const interval = setInterval(() => void check(), CHECK_INTERVAL_MS)
  return () => {
    stopped = true
    clearInterval(interval)
  }
}

/** Whether the server is up; assumed so until the first answer, so the page doesn't flash. */
export function useServerOnline(): boolean {
  const [online, setOnline] = useState(true)
  useEffect(() => watchServer(setOnline), [])
  return online
}
