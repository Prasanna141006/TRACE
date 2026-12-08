import { Activity, CircleAlert, LoaderCircle, RefreshCw } from 'lucide-react'
import { useServiceStatus } from '../hooks/useServiceStatus'

export function ServicePanel() {
  const { status, refresh } = useServiceStatus()

  return (
    <section className="panel" aria-labelledby="connection-heading">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 id="connection-heading" className="flex items-center gap-2.5 text-base font-semibold">
          <Activity size={19} className="text-accent" aria-hidden="true" /> API connection
        </h2>
        <button type="button" className="action" onClick={refresh} disabled={status.state === 'loading'}>
          <RefreshCw size={14} aria-hidden="true" /> Refresh
        </button>
      </div>
      {status.state === 'loading' && (
        <p role="status" className="flex items-center gap-2 text-sm text-muted">
          <LoaderCircle size={16} className="motion-safe:animate-spin" aria-hidden="true" /> Checking service status…
        </p>
      )}
      {status.state === 'error' && (
        <div role="alert" className="flex gap-2.5 rounded-lg border border-amber-300/20 bg-amber-300/5 p-3 text-sm text-amber-100">
          <CircleAlert size={17} className="mt-0.5 shrink-0" aria-hidden="true" />
          <div><p className="font-semibold">Service check failed</p><p className="mt-1">{status.message}</p></div>
        </div>
      )}
      {status.state === 'ready' && (
        <div role="status">
          <p className="flex items-center gap-2 text-sm font-medium text-emerald-300">
            <span className="size-2 rounded-full bg-current" aria-hidden="true" /> Connected
          </p>
          <dl className="mt-4 grid grid-cols-1 gap-y-3 border-t border-line pt-4 min-[420px]:grid-cols-3">
            <div><dt className="text-sm text-muted">Health</dt><dd className="mt-1 capitalize">{status.health.status}</dd></div>
            <div><dt className="text-sm text-muted">Readiness</dt><dd className="mt-1 capitalize">{status.readiness.status}</dd></div>
            <div><dt className="text-sm text-muted">API version</dt><dd className="mt-1">{status.info.version}</dd></div>
          </dl>
        </div>
      )}
    </section>
  )
}
