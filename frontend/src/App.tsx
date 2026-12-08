import { Route, Routes } from 'react-router-dom'
import { AuthProvider } from './components/AuthProvider'
import { RequireAuth } from './components/RequireAuth'
import { AppLayout } from './layouts/AppLayout'
import { Account } from './pages/Account'
import { Dashboard } from './pages/Dashboard'
import { MatchDetails, Matches } from './pages/Matches'
import { MyReports } from './pages/MyReports'
import { NotFound } from './pages/NotFound'
import { ReportDetails } from './pages/ReportDetails'
import { ReportForm } from './pages/ReportForm'
import { ServiceStatus } from './pages/ServiceStatus'
import { SignIn } from './pages/SignIn'

export function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<AppLayout />}>
          <Route element={<RequireAuth />}>
            <Route index element={<Dashboard />} />
            <Route path="account" element={<Account />} />
            <Route path="reports" element={<MyReports />} />
            <Route path="reports/lost" element={<ReportForm kind="lost" />} />
            <Route path="reports/found" element={<ReportForm kind="found" />} />
            <Route path="reports/:reportId" element={<ReportDetails />} />
            <Route path="matches" element={<Matches />} />
            <Route path="matches/:matchId" element={<MatchDetails />} />
          </Route>
          <Route path="sign-in" element={<SignIn />} />
          <Route path="service-status" element={<ServiceStatus />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </AuthProvider>
  )
}
