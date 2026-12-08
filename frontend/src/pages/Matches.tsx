import { ArrowLeft, ArrowRight, GitCompareArrows, MapPin } from 'lucide-react'
import { useCallback } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ReportError, ReportLoading } from '../components/ReportFeedback'
import { useReportData } from '../hooks/useReportData'
import { api } from '../services/api'
import type { MatchView } from '../types/matching'
import { formatReportLabel } from '../utils/reporting'

const confidenceStyle = {
  high: 'bg-emerald-300/10 text-emerald-200',
  medium: 'bg-accent/10 text-accent',
  low: 'bg-amber-300/10 text-amber-200',
}

function CandidateName({ match }: { match: MatchView }) {
  return `${formatReportLabel(match.candidate.kind)} report · ${formatReportLabel(match.candidate.category)}`
}

function MatchScore({ match }: { match: MatchView }) {
  const score = Math.round(match.score * 100)
  return (
    <div className="shrink-0 rounded-lg border border-line bg-canvas p-4 sm:min-w-38">
      <p className="text-xs font-medium text-muted">Match score</p>
      <p className="mt-1 text-3xl font-semibold tabular-nums text-accent">
        {score}<span className="ml-1 text-sm font-normal text-muted">/ 100</span>
      </p>
      <span className={`mt-2 inline-flex rounded-full px-2 py-1 text-xs font-semibold ${confidenceStyle[match.confidence]}`}>
        {formatReportLabel(match.confidence)} confidence
      </span>
    </div>
  )
}

function Evidence({ match }: { match: MatchView }) {
  return (
    <div className="grid gap-4 border-t border-line pt-4 sm:grid-cols-2">
      <div>
        <h3 className="text-sm font-semibold text-emerald-200">Similarities</h3>
        {match.matching_attributes.length ? (
          <ul className="mt-1.5 list-inside list-disc space-y-1 text-sm text-muted">
            {match.matching_attributes.map(attribute => <li key={attribute}>{attribute}</li>)}
          </ul>
        ) : <p className="mt-1.5 text-sm text-muted">Limited comparable details.</p>}
      </div>
      <div>
        <h3 className="text-sm font-semibold text-amber-200">Discrepancies</h3>
        {match.conflicting_attributes.length ? (
          <ul className="mt-1.5 list-inside list-disc space-y-1 text-sm text-muted">
            {match.conflicting_attributes.map(attribute => <li key={attribute}>{attribute}</li>)}
          </ul>
        ) : <p className="mt-1.5 text-sm text-muted">No conflicts identified.</p>}
      </div>
    </div>
  )
}

function MatchCard({ match }: { match: MatchView }) {
  return (
    <article className="panel space-y-5">
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto]">
        <div>
          <p className="text-sm break-words text-muted">Compared with {match.report_title}</p>
          <h2 className="mt-1 text-xl font-semibold"><CandidateName match={match} /></h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-200">{match.explanation}</p>
        </div>
        <MatchScore match={match} />
      </div>
      <Evidence match={match} />
      <div className="flex flex-wrap items-center gap-3">
        <Link to={`/reports/${match.report_id}`} className="action">View your report</Link>
        <Link to={`/matches/${match.id}`} className="report-back">View candidate details <ArrowRight size={16} aria-hidden="true" /></Link>
      </div>
    </article>
  )
}

export function Matches() {
  const [params] = useSearchParams()
  const reportId = params.get('report_id') || undefined
  const load = useCallback((token: string, signal: AbortSignal) => api.matches(token, signal, reportId), [reportId])
  const { result, retry } = useReportData(load)

  return (
    <div className="max-w-4xl">
      <header className="mb-7 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Matches</h1>
          <p className="mt-2 text-muted">Scores rank potential matches. Check the item details before taking action.</p>
        </div>
        {reportId && <Link to="/matches" className="action">All matches</Link>}
      </header>
      {result.status === 'loading' && <ReportLoading>Loading matches…</ReportLoading>}
      {result.status === 'error' && <ReportError message={result.message} retry={retry} />}
      {result.status === 'ready' && (result.data.length ? (
        <ul className="space-y-4" aria-label="Ranked candidates">
          {result.data.map(match => <li key={match.id}><MatchCard match={match} /></li>)}
        </ul>
      ) : (
        <section className="panel">
          <GitCompareArrows className="text-accent" size={24} aria-hidden="true" />
          <h2 className="mt-3 text-lg font-semibold">No matches yet</h2>
          <p className="mt-2 text-sm text-muted">
            {reportId ? 'Try again when more open reports are available.' : 'Run Analyse matches on one of your open reports.'}
          </p>
          <Link to={reportId ? `/reports/${reportId}` : '/reports'} className="action mt-4">
            {reportId ? 'Back to your report' : 'Open my reports'}
          </Link>
        </section>
      ))}
    </div>
  )
}

export function MatchDetails() {
  const { matchId = '' } = useParams()
  const load = useCallback((token: string, signal: AbortSignal) => api.match(token, signal, matchId), [matchId])
  const { result, retry } = useReportData(load)

  return (
    <div className="max-w-4xl">
      <Link className="report-back mb-5" to="/matches"><ArrowLeft size={16} aria-hidden="true" /> Matches</Link>
      {result.status === 'loading' && <ReportLoading>Loading candidate…</ReportLoading>}
      {result.status === 'error' && <ReportError message={result.message} retry={retry} />}
      {result.status === 'ready' && (
        <section className="panel space-y-5" aria-labelledby="candidate-title">
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto]">
            <div>
              <h1 id="candidate-title" className="text-2xl font-semibold tracking-tight"><CandidateName match={result.data} /></h1>
              <p className="mt-2 flex items-center gap-2 text-sm text-muted">
                <MapPin size={16} className="shrink-0 text-accent" aria-hidden="true" />
                {formatReportLabel(result.data.candidate.station_id)} Metro Station · {formatReportLabel(result.data.candidate.level)}
              </p>
              <p className="mt-3 text-sm leading-relaxed text-slate-200">{result.data.explanation}</p>
            </div>
            <MatchScore match={result.data} />
          </div>
          <Evidence match={result.data} />
          <div className="flex flex-wrap gap-3">
            <Link className="action" to={`/reports/${result.data.report_id}`}>View your report</Link>
            {result.data.candidate.owned && (
              <Link className="action" to={`/reports/${result.data.candidate_report_id}`}>Open candidate report</Link>
            )}
          </div>
        </section>
      )}
    </div>
  )
}
