import { ServicePanel } from '../components/ServicePanel'

export function ServiceStatus() {
  return (
    <>
      <h1 className="mb-2 text-3xl font-semibold tracking-tight sm:text-4xl">Service status</h1>
      <p className="mb-7 text-muted">Check whether the TRACE API is reachable and ready to serve requests.</p>
      <ServicePanel />
    </>
  )
}
