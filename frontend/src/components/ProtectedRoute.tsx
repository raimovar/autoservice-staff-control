import { useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'

import { apiRequest } from '../lib/api'
import { clearSession, isAuthenticated, saveSession } from '../lib/auth'

type SessionStatus = 'checking' | 'valid' | 'invalid'

export function ProtectedRoute({ children }: { children: JSX.Element }) {
  const [status, setStatus] = useState<SessionStatus>(() =>
    isAuthenticated() ? 'checking' : 'invalid',
  )

  useEffect(() => {
    let active = true

    async function validateSession() {
      if (!isAuthenticated()) {
        if (active) setStatus('invalid')
        return
      }

      try {
        const admin = await apiRequest<{ login: string; full_name: string }>('/api/v1/auth/me')
        const token = localStorage.getItem('autoservice_admin_token')
        if (token) saveSession(token, admin)
        if (active) setStatus('valid')
      } catch {
        clearSession()
        if (active) setStatus('invalid')
      }
    }

    void validateSession()

    return () => {
      active = false
    }
  }, [])

  if (status === 'checking') {
    return <main className="auth-page"><div className="auth-card">Проверка сессии...</div></main>
  }

  if (status === 'invalid') {
    return <Navigate to="/login" replace />
  }

  return children
}
