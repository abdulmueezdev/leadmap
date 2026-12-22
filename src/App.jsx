import { Suspense, lazy } from 'react'
import { Routes, Route } from 'react-router-dom'
import AuthGuard from './components/layout/AuthGuard'
import AppLayout from './components/layout/AppLayout'
import ErrorBoundary from './components/ErrorBoundary'
import './App.css'

const LoginPage = lazy(() => import('./pages/LoginPage'))
const ResetPasswordPage = lazy(() => import('./pages/ResetPasswordPage'))
const UpdatePasswordPage = lazy(() => import('./pages/UpdatePasswordPage'))
const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const DiscoverPage = lazy(() => import('./pages/DiscoverPage'))
const LeadsPage = lazy(() => import('./pages/LeadsPage'))
const ProspectsPage = lazy(() => import('./pages/ProspectsPage'))
const LeadDetailPage = lazy(() => import('./pages/LeadDetailPage'))
const RulesPage = lazy(() => import('./pages/RulesPage'))
const SuppressionPage = lazy(() => import('./pages/SuppressionPage'))
const ExportsPage = lazy(() => import('./pages/ExportsPage'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))

function RouteLoading() {
  return (
    <div role="status" aria-live="polite" style={{ padding: '24px', fontFamily: 'var(--font-ui)' }}>
      Loading workspace…
    </div>
  )
}

function App() {
  return (
    <ErrorBoundary>
      <Suspense fallback={<RouteLoading />}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/update-password" element={<UpdatePasswordPage />} />
          <Route element={<AuthGuard><AppLayout /></AuthGuard>}>
            <Route index element={<DashboardPage />} />
            <Route path="discover" element={<DiscoverPage />} />
            <Route path="leads" element={<LeadsPage />} />
            <Route path="prospects" element={<ProspectsPage />} />
            <Route path="leads/:id" element={<LeadDetailPage />} />
            <Route path="rules" element={<RulesPage />} />
            <Route path="suppression" element={<SuppressionPage />} />
            <Route path="exports" element={<ExportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </Suspense>
    </ErrorBoundary>
  )
}

export default App
