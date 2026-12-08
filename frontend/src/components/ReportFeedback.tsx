import { CircleAlert, LoaderCircle } from 'lucide-react'

export function ReportLoading({ children }: { children: string }) {
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-muted">
      <LoaderCircle className="motion-safe:animate-spin" size={17} aria-hidden="true" /> {children}
    </p>
  )
}

export function ReportError({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="rounded-lg border border-amber-300/25 bg-amber-300/5 p-4 text-amber-100">
      <p role="alert" className="flex items-start gap-2 text-sm">
        <CircleAlert size={17} className="shrink-0" aria-hidden="true" /> {message}
      </p>
      {retry && <button className="action mt-3" type="button" onClick={retry}>Try again</button>}
    </div>
  )
}
