const TOKEN_KEY = 'autoservice_admin_token'
const ADMIN_KEY = 'autoservice_admin_profile'

export type AdminProfile = {
  login: string
  full_name: string
}

export function saveSession(token: string, admin: AdminProfile) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(ADMIN_KEY, JSON.stringify(admin))
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function getAdmin(): AdminProfile | null {
  const raw = localStorage.getItem(ADMIN_KEY)
  if (!raw) return null

  try {
    return JSON.parse(raw) as AdminProfile
  } catch {
    return null
  }
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(ADMIN_KEY)
}

export function isAuthenticated() {
  return Boolean(getToken()) && Boolean(getAdmin())
}
