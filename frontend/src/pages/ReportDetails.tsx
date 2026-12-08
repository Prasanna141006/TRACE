import { ArrowLeft, Camera, CheckCircle2, MapPin } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { AnalyseMatches } from '../components/AnalyseMatches'
import { ReportBadges } from '../components/ReportBadges'
import { ReportError, ReportLoading } from '../components/ReportFeedback'
import { useAuth } from '../hooks/useAuth'
import { useObjectUrl } from '../hooks/useObjectUrl'
import { useReportData } from '../hooks/useReportData'
import { api } from '../services/api'
import { getRequestToken } from '../services/requestToken'
import type { ReportDetail } from '../types/reporting'
import { formatReportDate, formatReportLabel } from '../utils/reporting'

export function ReportDetails() {
  const { reportId = '' } = useParams()
  const { state } = useLocation()
  const load = useCallback((token: string, signal: AbortSignal) => api.report(token, signal, reportId), [reportId])
  const { result, retry } = useReportData(load)

  return (
    <div className="max-w-4xl">
      <Link className="report-back mb-5" to="/reports"><ArrowLeft size={16} aria-hidden="true" /> My reports</Link>
      {result.status === 'loading' && <ReportLoading>Loading report…</ReportLoading>}
      {result.status === 'error' && <ReportError message={result.message} retry={retry} />}
      {result.status === 'ready' && (
        <Details key={result.data.id} original={result.data} submitted={state?.submitted === true} />
      )}
    </div>
  )
}

function Details({ original, submitted }: { original: ReportDetail; submitted: boolean }) {
  const auth = useAuth()
  const [report, setReport] = useState(original)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [updated, setUpdated] = useState(false)
  const pending = useRef<AbortController | null>(null)

  useEffect(() => () => pending.current?.abort(), [])

  async function changeStatus() {
    if (pending.current || auth.status !== 'ready' || !auth.user) return
    const abort = new AbortController()
    pending.current = abort
    setBusy(true)
    setError('')
    setUpdated(false)
    try {
      const token = await getRequestToken(auth.user, abort.signal)
      const next = report.status === 'open' ? 'resolved' : 'open'
      const saved = await api.updateReportStatus(token, abort.signal, report.id, next)
      if (!abort.signal.aborted) {
        setReport(saved)
        setUpdated(true)
      }
    } catch (failure) {
      if (!abort.signal.aborted) setError(failure instanceof Error ? failure.message : 'Could not update your report.')
    } finally {
      pending.current = null
      if (!abort.signal.aborted) setBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      {submitted && (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-emerald-300/20 bg-emerald-300/5 p-4 text-sm text-emerald-200">
          <CheckCircle2 size={18} aria-hidden="true" /> Report submitted successfully.
        </p>
      )}
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <ReportBadges kind={report.kind} status={report.status} />
          <h1 className="mt-3 break-words text-3xl font-semibold tracking-tight sm:text-4xl">{report.title}</h1>
          <p className="mt-2 text-sm text-muted">Submitted <time dateTime={report.created_at}>{formatReportDate(report.created_at)}</time></p>
          {report.updated_at !== report.created_at && (
            <p className="mt-1 text-sm text-muted">Status updated <time dateTime={report.updated_at}>{formatReportDate(report.updated_at)}</time></p>
          )}
        </div>
        <div className="flex flex-wrap items-start gap-3">
          {report.status === 'open' && <AnalyseMatches reportId={report.id} disabled={busy} />}
          <button className="action" type="button" disabled={busy} onClick={changeStatus}>
            {busy ? 'Updating…' : report.status === 'open' ? 'Mark as resolved' : 'Reopen report'}
          </button>
        </div>
      </header>
      {error && <ReportError message={error} />}
      {updated && <p role="status" className="text-sm text-emerald-200">Report status updated.</p>}
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <section className="panel space-y-4">
          <h2 className="text-lg font-semibold">Item details</h2>
          <dl className="grid gap-4 sm:grid-cols-2">
            <Detail label="Category" value={formatReportLabel(report.category)} />
            <Detail label="Colour" value={report.colour} />
            {report.brand && <Detail label="Brand" value={report.brand} />}
          </dl>
          <dl className="space-y-4 border-t border-line pt-4">
            <Detail label="Description" value={report.description} />
            {report.distinctive_features && <Detail label="Distinctive features" value={report.distinctive_features} />}
            {report.notes && <Detail label="Additional notes" value={report.notes} />}
          </dl>
        </section>
        <div className="space-y-5">
          <section className="panel space-y-4">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <MapPin size={18} className="text-accent" aria-hidden="true" /> {report.kind === 'lost' ? 'Last known location' : 'Found location'}
            </h2>
            <dl className="space-y-4">
              <Detail label="Station" value={`${formatReportLabel(report.location.station_id)} Metro Station`} />
              <Detail label="Level and zone" value={`${formatReportLabel(report.location.level)} · ${formatReportLabel(report.location.zone)}`} />
              <Detail label={report.kind === 'lost' ? 'Approximate time lost' : 'Approximate time found'} value={formatReportDate(report.occurred_at)} />
            </dl>
          </section>
          {report.has_photo && <ReportPhoto id={report.id} />}
        </div>
      </div>
    </div>
  )
}

function Detail({ label, value }: { label: string; value: string }) {
  return <div><dt className="text-sm text-muted">{label}</dt><dd className="mt-1 break-words whitespace-pre-wrap">{value}</dd></div>
}

function ReportPhoto({ id }: { id: string }) {
  const load = useCallback((token: string, signal: AbortSignal) => api.reportPhoto(token, signal, id), [id])
  const { result, retry } = useReportData(load)
  const url = useObjectUrl(result.status === 'ready' ? result.data : null)

  return (
    <section className="panel space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <Camera size={18} className="text-accent" aria-hidden="true" /> Photograph
      </h2>
      {result.status === 'loading' && <ReportLoading>Loading photograph…</ReportLoading>}
      {result.status === 'error' && <ReportError message={result.message} retry={retry} />}
      {url && <img className="max-h-80 w-full rounded-lg border border-line object-contain" alt="Reported item" src={url} />}
    </section>
  )
}
