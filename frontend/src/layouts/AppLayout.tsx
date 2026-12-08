import { Activity, ClipboardList, GitCompareArrows, LayoutDashboard, Radar, UserRound } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

const navigation = [
  { to: '/', label: 'Overview', Icon: LayoutDashboard },
  { to: '/service-status', label: 'Service status', Icon: Activity },
]

export function AppLayout() {
  const auth = useAuth()
  const signedIn = auth.status === 'ready' && auth.user !== null
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[15rem_minmax(0,1fr)]">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <aside className="border-b border-line bg-sidebar md:border-r md:border-b-0">
        <div className="px-5 pt-5 md:sticky md:top-0 md:px-5 md:pt-8">
          <Link className="inline-flex items-center gap-3 rounded-md" to="/" aria-label="TRACE home">
            <span className="grid size-10 place-items-center rounded-lg border border-accent/30 bg-accent/10 text-accent">
              <Radar size={23} strokeWidth={1.65} aria-hidden="true" />
            </span>
            <span className="text-lg font-bold tracking-[.19em]">TRACE</span>
          </Link>
          <nav aria-label="Main navigation" className="mt-4 flex flex-wrap gap-2 pb-3 md:mt-12 md:flex-col md:pb-0">
            {navigation.map(({ to, label, Icon }) => (
              <NavLink className="nav-link" key={to} to={to} end>
                <Icon size={17} strokeWidth={1.75} aria-hidden="true" />
                {label}
              </NavLink>
            ))}
            {signedIn && (
              <>
                <NavLink className="nav-link" to="/reports">
                  <ClipboardList size={17} strokeWidth={1.75} aria-hidden="true" /> My reports
                </NavLink>
                <NavLink className="nav-link" to="/matches">
                  <GitCompareArrows size={17} strokeWidth={1.75} aria-hidden="true" /> Matches
                </NavLink>
              </>
            )}
            <NavLink className="nav-link" to={signedIn ? '/account' : '/sign-in'}>
              <UserRound size={17} strokeWidth={1.75} aria-hidden="true" />
              {signedIn ? 'Account' : 'Sign in'}
            </NavLink>
          </nav>
        </div>
      </aside>
      <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-9 md:py-12 lg:px-12">
        <Outlet />
      </main>
    </div>
  )
}
