import { signOut } from 'firebase/auth'
import type { Auth, User } from 'firebase/auth'
import { LogOut } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { api } from '../services/api'
import { getRequestToken } from '../services/requestToken'
import { authErrorMessage } from '../utils/auth'

type SessionCheck = { status: 'checking' | 'verified' } | { status: 'error'; message: string }

export function Account() {
  const auth = useAuth()
  if (auth.status !== 'ready' || !auth.user) return null
  return <AccountDetails key={auth.user.uid} user={auth.user} auth={auth.auth} />
}

function AccountDetails({ user, auth }: { user: User; auth: Auth }) {
  const [check, setCheck] = useState<SessionCheck>({ status: 'checking' })
  const [attempt, setAttempt] = useState(0)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const timeout = window.setTimeout(() => {
      setCheck({ status: 'error', message: 'The server took too long to verify your session.' })
      controller.abort()
    }, 8000)
    getRequestToken(user, controller.signal)
      .then((token) => api.me(token, controller.signal))
      .then((identity) => {
        if (identity.uid !== user.uid) throw new Error('The server returned a different account.')
        if (!controller.signal.aborted) setCheck({ status: 'verified' })
      })
      .catch((failure: unknown) => {
        if (controller.signal.aborted) return
        const message = failure instanceof Error && !(failure instanceof TypeError)
          ? authErrorMessage(failure, failure.message)
          : 'Could not verify your session with the TRACE API.'
        setCheck({ status: 'error', message })
      })
      .finally(() => window.clearTimeout(timeout))
    return () => { controller.abort(); window.clearTimeout(timeout) }
  }, [user, attempt])

  async function logout() {
    setBusy(true)
    setError('')
    try {
      await signOut(auth)
    } catch (failure) {
      setError(authErrorMessage(failure, 'Sign-out failed. Try again.'))
      setBusy(false)
    }
  }

  return (
    <section className="panel max-w-lg">
      <h1 className="text-3xl font-semibold tracking-tight">Your account</h1>
      <div className="mt-5 space-y-2">
        {user.email && <p className="break-all">{user.email}</p>}
        {user.phoneNumber && <p>{user.phoneNumber}</p>}
        {check.status === 'checking' && <p role="status" className="text-muted">Verifying your session…</p>}
        {check.status === 'verified' && <p role="status" className="text-emerald-300">Session verified</p>}
        {check.status === 'error' && <>
          <p role="alert" className="text-amber-100">{check.message}</p>
          <button className="action" type="button" onClick={() => {
            setCheck({ status: 'checking' })
            setAttempt((value) => value + 1)
          }}>Retry verification</button>
        </>}
        {error && <p role="alert" className="text-amber-100">{error}</p>}
      </div>
      <button className="action mt-6" type="button" disabled={busy} onClick={logout}>
        <LogOut size={16} aria-hidden="true" /> {busy ? 'Signing out…' : 'Sign out'}
      </button>
    </section>
  )
}
