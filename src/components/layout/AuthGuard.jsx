import { Navigate } from 'react-router-dom'

const AuthGuard = ({ children }) => {
  const token = localStorage.getItem('leadmap_mock_auth')
  if (!token) return <Navigate to="/login" replace />
  return children
}

export default AuthGuard
