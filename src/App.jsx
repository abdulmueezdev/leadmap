import { Routes, Route } from 'react-router-dom'
import AuthGuard from './components/layout/AuthGuard'
import AppLayout from './components/layout/AppLayout'
import ErrorBoundary from './components/ErrorBoundary'
import LoginPage from './pages/LoginPage'
import ResetPasswordPage from './pages/ResetPasswordPage'
import UpdatePasswordPage from './pages/UpdatePasswordPage'
import DashboardPage from './pages/DashboardPage'
import DiscoverPage from './pages/DiscoverPage'
import LeadsPage from './pages/LeadsPage'
import ProspectsPage from './pages/ProspectsPage'
import LeadDetailPage from './pages/LeadDetailPage'
import RulesPage from './pages/RulesPage'
import SuppressionPage from './pages/SuppressionPage'
import ExportsPage from './pages/ExportsPage'
import SettingsPage from './pages/SettingsPage'
import './App.css'

function App() {
  return (
    <ErrorBoundary>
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
    </ErrorBoundary>
  )
}

export default App
