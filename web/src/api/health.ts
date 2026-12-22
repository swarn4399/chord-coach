// Whether the analysis server is up (ADR-0044), and running this page's contracts (ADR-0056),
// from `GET /health` every few seconds.
import { useEffect, useState } from 'react'
import { CONTRACTS_VERSION } from './generated-vocab'

export const CHECK_INTERVAL_MS = 5000
export const CHECK_TIMEOUT_MS = 2000

/** 'outdated': the server answers, but with other contracts than this page was built for. */
export type ServerStatus = 'online' | 'offline' | 'outdated'

/**
 * One check: offline unless `/health` answers OK within the timeout. Through Vite's dev
 * proxy a stopped API shows up as an error status, not a network error.
 */
async function checkServer(): Promise<ServerStatus> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), CHECK_TIMEOUT_MS)
  try {
    const response = await fetch('/health', { signal: controller.signal })
    if (!response.ok) return 'offline'
    const health = (await response.json()) as { contracts_version?: number }
    return health.contracts_version === CONTRACTS_VERSION ? 'online' : 'outdated'
  } catch {
    return 'offline'
  } finally {
    clearTimeout(timeout)
  }
}

/** Checks now and every 5 s, reporting each answer; returns a function that stops it. */
export function watchServer(onAnswer: (status: ServerStatus) => void): () => void {
  let stopped = false
  const check = async () => {
    const status = await checkServer()
    if (!stopped) onAnswer(status)
  }
  void check()
  const interval = setInterval(() => void check(), CHECK_INTERVAL_MS)
  return () => {
    stopped = true
    clearInterval(interval)
  }
}

/** The server's status; assumed online until the first answer, so the page doesn't flash. */
export function useServerStatus(): ServerStatus {
  const [status, setStatus] = useState<ServerStatus>('online')
  useEffect(() => watchServer(setStatus), [])
  return status
}
