import { FormEvent, useEffect, useState } from 'react'

import { AdminLayout } from '../components/AdminLayout'
import { apiRequest, AuthRequiredError } from '../lib/api'
import { parseActivityEvents, type ActivityEvent } from '../lib/activity'
import { type Master } from '../lib/dashboard'

function getTodayDate(): string {
  return new Date().toISOString().slice(0, 10)
}

const eventTypeLabels: Record<string, string> = {
  master_created: 'Создание мастера',
  master_deleted: 'Удаление мастера',
  task_created: 'Создание задачи',
  task_status_updated: 'Смена статуса задачи',
}

export function ActivityPage() {
  const [masters, setMasters] = useState<Master[]>([])
  const [events, setEvents] = useState<ActivityEvent[]>([])
  const [selectedMasterId, setSelectedMasterId] = useState('')
  const [dateFrom, setDateFrom] = useState(getTodayDate())
  const [dateTo, setDateTo] = useState(getTodayDate())
  const [selectedEventType, setSelectedEventType] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingEvents, setLoadingEvents] = useState(false)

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

  async function loadMasters() {
    try {
      setLoading(true)
      setError('')
      const payload = await apiRequest<Master[]>('/api/v1/masters')
      setMasters(payload)
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось загрузить список мастеров')
    } finally {
      setLoading(false)
    }
  }

  async function loadActivity() {
    try {
      setLoadingEvents(true)
      setError('')
      const params = new URLSearchParams()
      if (selectedMasterId) params.set('master_id', selectedMasterId)
      if (dateFrom) params.set('date_from', dateFrom)
      if (dateTo) params.set('date_to', dateTo)
      if (selectedEventType) params.set('event_type', selectedEventType)

      const path = params.size ? `/api/v1/activity?${params.toString()}` : '/api/v1/activity'
      const payload = await apiRequest<unknown>(path)
      setEvents(parseActivityEvents(payload))
    } catch (err) {
      if (handleAuthError(err)) return
      setEvents([])
      setError(err instanceof Error ? err.message : 'Не удалось загрузить журнал активности')
    } finally {
      setLoadingEvents(false)
    }
  }

  useEffect(() => {
    void loadMasters()
    void loadActivity()
  }, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await loadActivity()
  }

  return (
    <AdminLayout
      title="Журнал активности"
      subtitle="Отслеживайте действия администратора по мастерам и задачам: создание, удаление, события без назначенного мастера и записи по уволенным мастерам."
    >
      {error ? <div className="error-banner page-error">{error}</div> : null}

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Фильтры журнала</h2>
            <p className="subtitle">Можно отобрать события по мастеру, дате и типу события.</p>
          </div>
          {loadingEvents ? <span className="badge">Обновляем…</span> : null}
        </div>

        <form className="stack-form" onSubmit={handleSubmit}>
          <div className="inline-grid reports-filter-grid">
            <label>
              Мастер
              <select value={selectedMasterId} onChange={(event) => setSelectedMasterId(event.target.value)} disabled={loading}>
                <option value="">Все мастера</option>
                {masters.map((master) => (
                  <option key={master.id} value={master.id}>
                    {master.full_name}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Дата от
              <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} />
            </label>

            <label>
              Дата до
              <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} />
            </label>

            <label>
              Тип события
              <select value={selectedEventType} onChange={(event) => setSelectedEventType(event.target.value)}>
                <option value="">Все события</option>
                <option value="master_created">Создание мастера</option>
                <option value="master_deleted">Удаление мастера</option>
                <option value="task_created">Создание задачи</option>
                <option value="task_status_updated">Смена статуса задачи</option>
              </select>
            </label>
          </div>

          <button type="submit" disabled={loadingEvents}>
            Показать события
          </button>
        </form>
      </section>

      <section className="panel report-panel">
        <div className="panel-header">
          <div>
            <h2>События</h2>
            <p className="subtitle">Новые события показываются сверху.</p>
          </div>
        </div>

        {loading && events.length === 0 ? <p>Загрузка журнала…</p> : null}
        {!loading && events.length === 0 ? <p className="empty-state">События по выбранным фильтрам не найдены.</p> : null}

        {events.length > 0 ? (
          <div className="task-list compact-list">
            {events.map((event) => (
              <article key={event.id} className="task-card">
                <div className="task-card__header">
                  <div>
                    <h3>{eventTypeLabels[event.event_type] ?? event.event_type}</h3>
                    <p>{event.description}</p>
                  </div>
                  <span className="badge">{event.source}</span>
                </div>

                <div className="task-meta">
                  <span><strong>Когда:</strong> {event.created_at}</span>
                  <span><strong>Мастер:</strong> {event.master?.full_name ?? '—'}</span>
                  <span><strong>Task ID:</strong> {event.task_id ?? '—'}</span>
                </div>
              </article>
            ))}
          </div>
        ) : null}
      </section>
    </AdminLayout>
  )
}
