import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { ApiInfo, HealthResponse, ReadinessResponse } from '../types/api'

type Status =
  | { state: 'loading' }
  | { state: 'error'; message: string }
  | { state: 'ready'; info: ApiInfo; health: HealthResponse; readiness: ReadinessResponse }

export function useServiceStatus() {
  const [status, setStatus] = useState<Status>({ state: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const timeout = window.setTimeout(() => {
      setStatus({ state: 'error', message: 'The service took too long to respond.' })
      controller.abort()
    }, 8000)

    Promise.all([api.info(controller.signal), api.health(controller.signal), api.readiness(controller.signal)])
      .then(([info, health, readiness]) => {
        if (!controller.signal.aborted) setStatus({ state: 'ready', info, health, readiness })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          const message = error instanceof TypeError
            ? 'Could not reach the TRACE API.'
            : error instanceof Error ? error.message : 'Could not check service status.'
          setStatus({ state: 'error', message })
          controller.abort()
        }
      })
      .finally(() => window.clearTimeout(timeout))

    return () => {
      window.clearTimeout(timeout)
      controller.abort()
    }
  }, [attempt])

  function refresh() {
    setStatus({ state: 'loading' })
    setAttempt((previous) => previous + 1)
  }

  return { status, refresh }
}
