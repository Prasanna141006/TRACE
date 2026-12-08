import {
  createUserWithEmailAndPassword, RecaptchaVerifier, signInWithEmailAndPassword, signInWithPhoneNumber,
} from 'firebase/auth'
import type { Auth, ConfirmationResult } from 'firebase/auth'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { authErrorMessage } from '../utils/auth'

type Mode = 'login' | 'register' | 'phone'

const modes = { login: 'Sign in', register: 'Create account', phone: 'Use phone' } satisfies Record<Mode, string>

export function SignIn() {
  const session = useAuth()
  const location = useLocation()

  if (session.status === 'loading') return <p role="status">Checking your session…</p>
  if (session.status === 'unavailable') {
    return <section className="panel max-w-lg"><h1 className="text-2xl font-semibold">Sign in to TRACE</h1>
      <p role="alert" className="mt-4 text-amber-100">{session.message}</p></section>
  }
  if (session.user) return <Navigate to={location.state?.returnTo === '/account' ? '/account' : '/'} replace />
  return <SignInForm auth={session.auth} />
}

function SignInForm({ auth }: { auth: Auth }) {
  const [mode, setMode] = useState<Mode>('login')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirmation, setConfirmation] = useState<ConfirmationResult | null>(null)
  const captcha = useRef<HTMLDivElement>(null)
  const verifier = useRef<RecaptchaVerifier | null>(null)

  function clearCaptcha() {
    verifier.current?.clear()
    verifier.current = null
  }

  useEffect(() => clearCaptcha, [])

  function switchMode(next: Mode) {
    if (mode === next) return
    setMode(next)
    setConfirmation(null)
    setError('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const email = String(data.get('email') ?? '').trim()
    const password = String(data.get('password') ?? '')
    const phone = String(data.get('phone') ?? '').replace(/[\s()-]/g, '')
    const code = String(data.get('code') ?? '').trim()

    if (mode === 'register' && password !== data.get('confirm-password')) {
      setError('The passwords do not match.')
      return
    }
    if (mode === 'phone' && !confirmation && !/^\+[1-9]\d{6,14}$/.test(phone)) {
      setError('Enter your phone number with its country code, for example +919876543210.')
      return
    }
    if (mode === 'phone' && confirmation && !/^\d{6}$/.test(code)) {
      setError('Enter the six-digit code from your SMS.')
      return
    }

    setError('')
    setBusy(true)
    try {
      if (mode === 'register') {
        await createUserWithEmailAndPassword(auth, email, password)
      } else if (mode === 'login') {
        await signInWithEmailAndPassword(auth, email, password)
      } else if (confirmation) {
        await confirmation.confirm(code)
      } else if (captcha.current) {
        verifier.current = new RecaptchaVerifier(auth, captcha.current, { size: 'normal' })
        setConfirmation(await signInWithPhoneNumber(auth, phone, verifier.current))
      }
    } catch (failure) {
      setError(authErrorMessage(failure, 'We could not complete sign-in. Try again.'))
    } finally {
      clearCaptcha()
      setBusy(false)
    }
  }

  const submitLabel = mode === 'phone' ? (confirmation ? 'Verify code' : 'Send code') : modes[mode]

  return (
    <section className="panel max-w-lg" aria-labelledby="sign-in-heading">
      <h1 id="sign-in-heading" className="text-3xl font-semibold tracking-tight">Sign in to TRACE</h1>
      <div className="mt-6 flex flex-wrap gap-2" role="group" aria-label="Sign-in method">
        {(Object.keys(modes) as Mode[]).map((key) => (
          <button key={key} className="action" type="button" aria-pressed={key === mode}
            disabled={busy} onClick={() => switchMode(key)}>{modes[key]}</button>
        ))}
      </div>
      <form key={mode} className="mt-6 grid gap-4" onSubmit={submit} aria-busy={busy}>
        {mode !== 'phone' && <>
          <label className="auth-label">Email
            <input name="email" type="email" autoComplete="email" required maxLength={254} disabled={busy} />
          </label>
          <label className="auth-label">Password
            <input name="password" type="password" required minLength={mode === 'register' ? 6 : undefined}
              maxLength={4096} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} disabled={busy} />
          </label>
          {mode === 'register' && <label className="auth-label">Confirm password
            <input name="confirm-password" type="password" autoComplete="new-password"
              required minLength={6} maxLength={4096} disabled={busy} />
          </label>}
        </>}
        {mode === 'phone' && (confirmation ? (
          <>
            <label className="auth-label">SMS verification code
              <input name="code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} required disabled={busy} />
            </label>
            <button className="justify-self-start text-sm text-accent underline" type="button" disabled={busy}
              onClick={() => { setConfirmation(null); setError('') }}>Request a new code</button>
          </>
        ) : (
          <>
            <label className="auth-label">Phone number
              <input name="phone" type="tel" autoComplete="tel" placeholder="+91…" maxLength={32} required disabled={busy} />
            </label>
            <p className="text-sm text-muted">Firebase uses your number to verify sign-in and prevent abuse. Standard SMS rates may apply.</p>
            <div ref={captcha} className="min-w-0 overflow-x-auto" />
          </>
        ))}
        {error && <p role="alert" className="text-sm text-amber-100">{error}</p>}
        <button className="action justify-self-start" type="submit" disabled={busy}>
          {busy ? 'Please wait…' : submitLabel}
        </button>
      </form>
    </section>
  )
}
