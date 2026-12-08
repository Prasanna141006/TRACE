import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'

export function RequireAuth() {
  const auth = useAuth()
  const location = useLocation()

  if (auth.status === 'loading') return <p role="status">Checking your session…</p>
  if (auth.status === 'unavailable' || !auth.user) {
    return <Navigate to="/sign-in" state={{ returnTo: location.pathname }} replace />
  }

  return <Outlet />
}
