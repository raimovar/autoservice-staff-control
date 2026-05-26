import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'

import { clearSession, getAdmin } from '../lib/auth'

type AdminLayoutProps = {
  title: string
  subtitle: string
  children: ReactNode
}

export function AdminLayout({ title, subtitle, children }: AdminLayoutProps) {
  const admin = getAdmin()

  function handleLogout() {
    clearSession()
    window.location.href = '/login'
  }

  return (
    <main className="page">
      <header className="topbar">
        <div>
          <p className="eyebrow">Autoservice Admin</p>
          <h1>{title}</h1>
          <p className="subtitle">{subtitle}</p>
          <nav className="section-nav" aria-label="Основные разделы">
            <NavLink to="/" end className={({ isActive }) => isActive ? 'secondary-button nav-link active' : 'secondary-button nav-link'}>
              Dashboard
            </NavLink>
            <NavLink to="/masters" className={({ isActive }) => isActive ? 'secondary-button nav-link active' : 'secondary-button nav-link'}>
              Мастера
            </NavLink>
            <NavLink to="/tasks" className={({ isActive }) => isActive ? 'secondary-button nav-link active' : 'secondary-button nav-link'}>
              Работы
            </NavLink>
            <NavLink to="/customers" className={({ isActive }) => isActive ? 'secondary-button nav-link active' : 'secondary-button nav-link'}>
              Клиенты и авто
            </NavLink>
            <NavLink to="/reports" className={({ isActive }) => isActive ? 'secondary-button nav-link active' : 'secondary-button nav-link'}>
              Отчёты
            </NavLink>
            <NavLink to="/activity" className={({ isActive }) => isActive ? 'secondary-button nav-link active' : 'secondary-button nav-link'}>
              Журнал
            </NavLink>
          </nav>
          <p className="subtitle admin-greeting">Добро пожаловать, {admin?.full_name ?? admin?.login ?? 'администратор'}.</p>
        </div>

        <button className="secondary-button" onClick={handleLogout}>
          Выйти
        </button>
      </header>

      {children}
    </main>
  )
}
