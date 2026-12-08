import { ArrowRight, ArrowUpRight, PackageCheck, Search } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ServicePanel } from '../components/ServicePanel'

export function Dashboard() {
  return (
    <>
      <section className="hero">
        <div className="radar" aria-hidden="true"><span /><span /><span /><i /></div>
        <div className="relative max-w-xl">
          <p className="mb-5 text-sm font-medium text-accent">The Intelligent Lost &amp; Found Network</p>
          <h1 className="text-4xl leading-[1.06] font-semibold tracking-tight sm:text-5xl lg:text-6xl">
            Every lost item<br className="hidden sm:block" /> leaves a trail.
          </h1>
        </div>
      </section>
      <section aria-labelledby="reporting-heading" className="mt-8">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 id="reporting-heading" className="text-xl font-semibold tracking-tight">Lost &amp; found</h2>
          <Link to="/reports" className="report-back">View my reports <ArrowRight size={15} aria-hidden="true" /></Link>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Link to="/reports/lost" className="report-entry group">
            <Search size={22} className="text-accent" aria-hidden="true" />
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">Report a lost item</span>
              <span className="mt-1 block text-sm text-muted">Record what went missing and where you last had it.</span>
            </span>
            <ArrowRight size={17} className="shrink-0 text-accent" aria-hidden="true" />
          </Link>
          <Link to="/reports/found" className="report-entry group">
            <PackageCheck size={22} className="text-accent" aria-hidden="true" />
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">Report a found item</span>
              <span className="mt-1 block text-sm text-muted">Record what you found and its location.</span>
            </span>
            <ArrowRight size={17} className="shrink-0 text-accent" aria-hidden="true" />
          </Link>
        </div>
      </section>
      <div className="mt-9 mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="text-xl font-semibold tracking-tight">Platform overview</h2>
        <Link to="/service-status" className="inline-flex items-center gap-1.5 rounded text-sm text-accent hover:underline">
          Service status <ArrowUpRight size={15} aria-hidden="true" />
        </Link>
      </div>
      <ServicePanel />
    </>
  )
}
