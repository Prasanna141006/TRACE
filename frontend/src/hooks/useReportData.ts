import { useEffect, useState } from 'react'
import type { User } from 'firebase/auth'
import { getRequestToken } from '../services/requestToken'
import { useAuth } from './useAuth'

type ReportData<T> =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; data: T }

export function useReportData<T>(load: (token: string, signal: AbortSignal) => Promise<T>) {
  const auth = useAuth()
  const user = auth.status === 'ready' ? auth.user : null
  const [attempt, setAttempt] = useState(0)
  const [response, setResponse] = useState<{
    user: User; load: typeof load; attempt: number; result: ReportData<T>
  } | null>(null)

  useEffect(() => {
    if (!user) return
    const abort = new AbortController()
    const publish = (result: ReportData<T>) => setResponse({ user, load, attempt, result })
    const timeout = window.setTimeout(() => {
      publish({ status: 'error', message: 'TRACE took too long to respond.' })
      abort.abort()
    }, 28_000)
    getRequestToken(user, abort.signal)
      .then((token) => load(token, abort.signal))
      .then((data) => {
        if (!abort.signal.aborted) publish({ status: 'ready', data })
      })
      .catch((error: unknown) => {
        if (!abort.signal.aborted) {
          const message = error instanceof Error && !(error instanceof TypeError)
            ? error.message : 'Could not reach TRACE. Try again.'
          publish({ status: 'error', message })
        }
      })
      .finally(() => window.clearTimeout(timeout))
    return () => {
      window.clearTimeout(timeout)
      abort.abort()
    }
  }, [user, load, attempt])

  const result: ReportData<T> = response?.user === user && response.load === load && response.attempt === attempt
    ? response.result : { status: 'loading' }
  return { result, retry: () => setAttempt((value) => value + 1) }
}
