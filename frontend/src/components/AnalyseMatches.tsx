import { ScanSearch } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { api } from '../services/api'
import { getRequestToken } from '../services/requestToken'
import { ReportError } from './ReportFeedback'

export function AnalyseMatches({ reportId, disabled }: { reportId: string; disabled: boolean }) {
  const auth = useAuth()
  const navigate = useNavigate()
  const active = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => () => active.current?.abort(), [])

  async function analyse() {
    if (active.current || auth.status !== 'ready' || !auth.user) return
    const controller = new AbortController()
    active.current = controller
    const timeout = window.setTimeout(() => {
      setError('Analysis is taking longer than expected. Check Matches or try again.')
      setBusy(false)
      controller.abort()
    }, 75_000)
    setError('')
    setBusy(true)
    try {
      const token = await getRequestToken(auth.user, controller.signal)
      await api.analyseMatches(token, controller.signal, reportId)
      if (!controller.signal.aborted) await navigate(`/matches?report_id=${encodeURIComponent(reportId)}`)
    } catch (failure) {
      if (!controller.signal.aborted) {
        setError(failure instanceof Error && !(failure instanceof TypeError)
          ? failure.message : 'Could not reach TRACE. Try again.')
      }
    } finally {
      window.clearTimeout(timeout)
      active.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <div>
      <button className="report-primary" type="button" aria-busy={busy} disabled={busy || disabled} onClick={analyse}>
        <ScanSearch size={18} aria-hidden="true" /> {busy ? 'Analysing matches…' : 'Analyse matches'}
      </button>
      {busy && <span role="status" className="sr-only">Gemini is analysing this report.</span>}
      {error && <div className="mt-3"><ReportError message={error} /></div>}
    </div>
  )
}
