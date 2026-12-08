import { ArrowRight, ClipboardList, MapPin, PackageCheck, Search } from 'lucide-react'
import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ReportError, ReportLoading } from '../components/ReportFeedback'
import { ReportBadges } from '../components/ReportBadges'
import { useReportData } from '../hooks/useReportData'
import { api } from '../services/api'
import { formatReportDate, formatReportLabel } from '../utils/reporting'

export function MyReports() {
  const [params, setParams] = useSearchParams()
  const cursor = params.get('cursor') ?? undefined
  const load = useCallback((token: string, signal: AbortSignal) => api.reports(token, signal, cursor), [cursor])
  const { result, retry } = useReportData(load)

  return (
    <>
      <header className="mb-7 flex flex-wrap items-start justify-between gap-5">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">My reports</h1>
          <p className="mt-2 text-muted">Track and update the items you’ve reported.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link className="action" to="/reports/lost"><Search size={16} aria-hidden="true" /> Report lost item</Link>
          <Link className="action" to="/reports/found"><PackageCheck size={16} aria-hidden="true" /> Report found item</Link>
        </div>
      </header>
      {result.status === 'loading' && <ReportLoading>Loading your reports…</ReportLoading>}
      {result.status === 'error' && <ReportError message={result.message} retry={retry} />}
      {result.status === 'ready' && result.data.items.length === 0 && (
        <section className="panel">
          <ClipboardList size={24} className="text-accent" aria-hidden="true" />
          <h2 className="mt-3 text-lg font-semibold">{cursor ? 'No more reports' : 'You haven’t submitted any reports'}</h2>
          {!cursor && <p className="mt-1 text-sm text-muted">Report a lost or found item to get started.</p>}
        </section>
      )}
      {result.status === 'ready' && result.data.items.length > 0 && (
        <ul className="space-y-3" aria-label="Your reports">
          {result.data.items.map((report) => (
            <li key={report.id}>
              <Link to={`/reports/${report.id}`} className="group grid gap-3 rounded-xl border border-line bg-surface p-5 hover:border-accent/40 sm:grid-cols-[1fr_auto] sm:items-center">
                <div className="min-w-0">
                  <ReportBadges kind={report.kind} status={report.status} />
                  <h2 className="mt-2 break-words text-lg font-semibold group-hover:text-accent">{report.title}</h2>
                  <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
                    <MapPin size={15} className="shrink-0" aria-hidden="true" />
                    {formatReportLabel(report.location.level)} · {formatReportLabel(report.location.zone)}
                  </p>
                </div>
                <div className="flex items-center gap-3 text-sm text-muted">
                  <span>Submitted <time dateTime={report.created_at}>{formatReportDate(report.created_at)}</time></span>
                  <ArrowRight size={17} className="shrink-0 text-accent" aria-hidden="true" />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {(cursor || (result.status === 'ready' && result.data.next_cursor)) && (
        <nav aria-label="Report pages" className="mt-5 flex flex-wrap gap-3">
          {cursor && <button className="action" type="button" onClick={() => setParams({})}>Newest reports</button>}
          {result.status === 'ready' && result.data.next_cursor && (
            <button className="action" type="button" onClick={() => {
              if (result.data.next_cursor) setParams({ cursor: result.data.next_cursor })
            }}>Older reports <ArrowRight size={15} aria-hidden="true" /></button>
          )}
        </nav>
      )}
    </>
  )
}
