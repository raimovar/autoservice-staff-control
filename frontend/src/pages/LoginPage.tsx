import { FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { saveSession } from '../lib/auth'
import { apiRequest } from '../lib/api'

type LoginResponse = {
  access_token: string
  token_type: string
  admin: {
    login: string
    full_name: string
  }
}

export function LoginPage() {
  const navigate = useNavigate()
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError('')

    try {
      const payload = await apiRequest<LoginResponse>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify({ login, password }),
        withAuth: false,
      })
      saveSession(payload.access_token, payload.admin)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось войти')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <p className="eyebrow">Autoservice Admin</p>
        <h1>Вход администратора</h1>
        <p className="subtitle">Войдите, чтобы управлять мастерами, задачами и историей работ.</p>

        <label>
          Логин
          <input value={login} onChange={(event) => setLogin(event.target.value)} />
        </label>

        <label>
          Пароль
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>

        {error ? <div className="error-banner">{error}</div> : null}

        <button type="submit" disabled={submitting}>
          {submitting ? 'Вход...' : 'Войти'}
        </button>
      </form>
    </main>
  )
}
