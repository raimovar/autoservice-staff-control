import { FormEvent, useEffect, useState } from 'react'

import { AdminLayout } from '../components/AdminLayout'
import { apiRequest, AuthRequiredError } from '../lib/api'
import { type Master } from '../lib/dashboard'
import { formatReportMasterOptionLabel, getLocalTodayDate, parseMasterReport, type MasterReport, validateReportDateRange } from '../lib/reports'

const statusLabels = {
  planned: 'Планируется',
  in_progress: 'В работе',
  completed: 'Выполнено',
} as const

export function ReportsPage() {
  const [masters, setMasters] = useState<Master[]>([])
  const [selectedMasterId, setSelectedMasterId] = useState('')
  const [dateFrom, setDateFrom] = useState(getLocalTodayDate())
  const [dateTo, setDateTo] = useState(getLocalTodayDate())
  const [report, setReport] = useState<MasterReport | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingReport, setLoadingReport] = useState(false)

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
      setSelectedMasterId((current) => current || payload[0]?.id || '')
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось загрузить список мастеров')
    } finally {
      setLoading(false)
    }
  }

  async function loadReport(masterId: string, nextDateFrom: string, nextDateTo: string) {
    if (!masterId) {
      setReport(null)
      return
    }

    try {
      validateReportDateRange(nextDateFrom, nextDateTo)
      setLoadingReport(true)
      setError('')
      const params = new URLSearchParams({
        date_from: nextDateFrom,
        date_to: nextDateTo,
      })
      const payload = await apiRequest<unknown>(`/api/v1/reports/masters/${masterId}?${params.toString()}`)
      setReport(parseMasterReport(payload))
    } catch (err) {
      if (handleAuthError(err)) return
      setReport(null)
      setError(err instanceof Error ? err.message : 'Не удалось сформировать отчёт')
    } finally {
      setLoadingReport(false)
    }
  }

  useEffect(() => {
    void loadMasters()
  }, [])

  useEffect(() => {
    if (!selectedMasterId) return
    void loadReport(selectedMasterId, dateFrom, dateTo)
  }, [selectedMasterId])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await loadReport(selectedMasterId, dateFrom, dateTo)
  }

  const cards = [
    { label: 'Всего работ', value: String(report?.summary.total ?? 0) },
    { label: 'Планируется', value: String(report?.summary.planned ?? 0) },
    { label: 'В работе', value: String(report?.summary.in_progress ?? 0) },
    { label: 'Выполнено', value: String(report?.summary.completed ?? 0) },
  ]

  return (
    <AdminLayout
      title="Отчёты по мастерам"
      subtitle="Формируйте отчёт по выбранному мастеру за период: загрузка, статусы работ, задачи без назначенного мастера и история даже по уволенным мастерам."
    >
      {error ? <div className="error-banner page-error">{error}</div> : null}

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Параметры отчёта</h2>
            <p className="subtitle">Выберите мастера и диапазон дат, чтобы получить сводку и расшифровку по задачам.</p>
          </div>
          {loadingReport ? <span className="badge">Обновляем…</span> : null}
        </div>

        <form className="stack-form" onSubmit={handleSubmit}>
          <div className="inline-grid reports-filter-grid">
            <label>
              Мастер
              <select value={selectedMasterId} onChange={(event) => setSelectedMasterId(event.target.value)} disabled={loading || masters.length === 0}>
                {masters.length === 0 ? <option value="">Нет доступных мастеров</option> : null}
                {masters.map((master) => (
                  <option key={master.id} value={master.id}>
                    {formatReportMasterOptionLabel(master)}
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
          </div>

          <button type="submit" disabled={!selectedMasterId || loadingReport}>
            Сформировать отчёт
          </button>
        </form>
      </section>

      <section className="grid report-summary-grid">
        {cards.map((card) => (
          <article key={card.label} className="card">
            <span>{card.label}</span>
            <strong>{card.value}</strong>
          </article>
        ))}
      </section>

      <section className="panel report-panel">
        <div className="panel-header">
          <div>
            <h2>Сводка по мастеру</h2>
            <p className="subtitle">
              {report
                ? `${report.master.full_name} · период ${report.period.date_from} — ${report.period.date_to}`
                : 'Выберите параметры отчёта, чтобы увидеть данные.'}
            </p>
          </div>
        </div>

        {loading && !report ? <p>Загрузка мастеров…</p> : null}
        {!loading && masters.length === 0 ? <p className="empty-state">Сначала добавьте хотя бы одного мастера на dashboard.</p> : null}
        {!loading && report && report.tasks.length === 0 ? <p className="empty-state">За выбранный период у мастера нет задач.</p> : null}

        {report && report.tasks.length > 0 ? (
          <div className="task-list compact-list">
            {report.tasks.map((task) => (
              <article key={task.id} className="task-card">
                <div className="task-card__header">
                  <div>
                    <h3>{task.title}</h3>
                    <p>{task.description}</p>
                  </div>
                  <span className={`badge badge-${task.status}`}>{statusLabels[task.status]}</span>
                </div>

                <div className="task-meta">
                  <span><strong>Дата:</strong> {task.work_date}</span>
                  <span><strong>Клиент:</strong> {task.client_name ?? '—'}</span>
                  <span><strong>Телефон:</strong> {task.client_phone ?? '—'}</span>
                  <span><strong>Авто:</strong> {task.vehicle_plate ?? '—'}</span>
                </div>
              </article>
            ))}
          </div>
        ) : null}
      </section>
    </AdminLayout>
  )
}
