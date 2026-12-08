import type { ReportKind, ReportStatus } from '../types/reporting'

export function ReportBadges({ kind, status }: { kind: ReportKind; status: ReportStatus }) {
  return (
    <div className="flex flex-wrap gap-2 text-xs font-semibold">
      <span className={kind === 'lost' ? 'report-badge bg-amber-300/10 text-amber-200' : 'report-badge bg-accent/10 text-accent'}>
        {kind === 'lost' ? 'Lost item' : 'Found item'}
      </span>
      <span className={status === 'resolved' ? 'report-badge bg-emerald-300/10 text-emerald-200' : 'report-badge bg-line text-slate-200'}>
        {status === 'resolved' ? 'Resolved' : 'Open'}
      </span>
    </div>
  )
}
