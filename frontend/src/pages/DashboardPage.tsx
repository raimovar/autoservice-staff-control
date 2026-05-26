import { useEffect, useState } from 'react'

import { AdminLayout } from '../components/AdminLayout'
import { apiRequest, AuthRequiredError } from '../lib/api'
import { getMasterStatusMeta, parseDashboardSummary, type DashboardSummary, type Master } from '../lib/dashboard'

function getTodayDate(): string {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function DashboardMastersGrid({ summary }: { summary: DashboardSummary | null }) {
  return (
    <div className="dashboard-master-grid">
      {summary?.masters.map((card) => (
        <article key={card.master.id} className="list-item dashboard-master-card">
          <div className="dashboard-master-card__header">
            <div>
              <strong>{card.master.full_name}</strong>
              {card.master.dismissal_date ? (
                <p className="subtitle">Дата увольнения: {card.master.dismissal_date}</p>
              ) : null}
            </div>
            <span className={getMasterStatusMeta(card.master).badgeClass}>{getMasterStatusMeta(card.master).label}</span>
          </div>

          <div className="task-list compact-list">
            {card.tasks.map((task) => (
              <article key={task.id} className="task-card">
                <div className="task-card__header">
                  <div>
                    <h3>{task.title}</h3>
                    <p>{task.description}</p>
                  </div>
                  <span className={`badge badge-${task.status}`}>
                    {task.status === 'planned' ? 'Планируется' : task.status === 'in_progress' ? 'В работе' : 'Выполнено'}
                  </span>
                </div>
                <div className="task-meta">
                  <span>Дата: {task.work_date}</span>
                  <span>Клиент: {task.client_name || '—'}</span>
                  <span>Авто: {task.vehicle_plate || '—'}</span>
                </div>
              </article>
            ))}
            {!card.tasks.length ? <p className="empty-state">На выбранную дату задач нет.</p> : null}
          </div>
        </article>
      ))}
    </div>
  )
}

export function DashboardPage() {
  const [masters, setMasters] = useState<Master[]>([])
  const [selectedWorkDate, setSelectedWorkDate] = useState(getTodayDate())
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const cards = [
    { label: 'Сотрудники', value: String(summary?.masters_total ?? masters.length) },
    { label: 'Открытые задачи', value: String(summary ? summary.planned_total + summary.in_progress_total : 0) },
    { label: 'Работы в процессе', value: String(summary?.in_progress_total ?? 0) },
    { label: 'Завершено', value: String(summary?.completed_total ?? 0) },
  ]

  function redirectToLogin() {
    window.location.href = '/login'
  }

  function handleAuthError(err: unknown): boolean {
    if (err instanceof AuthRequiredError) {
      redirectToLogin()
      return true
    }
    return false
  }

  async function loadData(workDate?: string) {
    try {
      setLoading(true)
      setError('')

      const summaryPath = workDate ? `/api/v1/dashboard/summary?work_date=${encodeURIComponent(workDate)}` : '/api/v1/dashboard/summary'

      const [mastersPayload, summaryRawPayload] = await Promise.all([
        apiRequest<Master[]>('/api/v1/masters'),
        apiRequest<unknown>(summaryPath),
      ])
      setMasters(mastersPayload)
      setSummary(parseDashboardSummary(summaryRawPayload))
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось загрузить данные')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData(selectedWorkDate)
  }, [selectedWorkDate])

  return (
    <AdminLayout
      title="Контроль работ сотрудников автосервиса"
      subtitle={`Dashboard по мастерам за ${summary?.date ?? selectedWorkDate}. Здесь видны статусы активных и уволенных мастеров, а управление мастерами и работами вынесено в отдельные вкладки.`}
    >
      {error ? <div className="error-banner page-error">{error}</div> : null}

      <section className="grid">
        {cards.map((card) => (
          <article key={card.label} className="card">
            <span>{card.label}</span>
            <strong>{loading ? '...' : card.value}</strong>
          </article>
        ))}
      </section>

      <section className="panel">
        <div className="panel-header tasks-header">
          <div>
            <h2>Dashboard по мастерам</h2>
            <p className="subtitle">Сводка по всем мастерам за {summary?.date ?? selectedWorkDate}.</p>
          </div>
          <label className="filter">
            Дата dashboard
            <input type="date" value={selectedWorkDate} onChange={(event) => setSelectedWorkDate(event.target.value)} />
          </label>
        </div>

        <DashboardMastersGrid summary={summary} />
      </section>
    </AdminLayout>
  )
}
