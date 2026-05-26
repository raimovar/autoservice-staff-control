import { FormEvent, useEffect, useState } from 'react'

import { AdminLayout } from '../components/AdminLayout'
import { apiRequest, AuthRequiredError } from '../lib/api'
import { type Master } from '../lib/dashboard'

type DismissalDrafts = Record<string, string>

export function MastersPage() {
  const [masters, setMasters] = useState<Master[]>([])
  const [masterName, setMasterName] = useState('')
  const [dismissalDates, setDismissalDates] = useState<DismissalDrafts>({})
  const [pendingDismissalMasterId, setPendingDismissalMasterId] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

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
      const mastersPayload = await apiRequest<Master[]>('/api/v1/masters')
      setMasters(mastersPayload)
      setDismissalDates((current) => {
        const next: DismissalDrafts = {}
        mastersPayload.forEach((master) => {
          next[master.id] = current[master.id] ?? master.dismissal_date ?? ''
        })
        return next
      })
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось загрузить мастеров')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadMasters()
  }, [])

  async function handleCreateMaster(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')

    try {
      await apiRequest('/api/v1/masters', {
        method: 'POST',
        body: JSON.stringify({
          full_name: masterName,
          telegram_user_id: null,
          is_active: true,
        }),
      })
      setMasterName('')
      await loadMasters()
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось создать мастера')
    }
  }

  async function handleDismissMaster(masterId: string) {
    const dismissalDate = dismissalDates[masterId]?.trim()
    if (!dismissalDate) {
      setError('Укажите дату увольнения')
      return
    }

    setError('')
    setPendingDismissalMasterId(masterId)

    try {
      const updatedMaster = await apiRequest<Master>(`/api/v1/masters/${masterId}`, {
        method: 'PATCH',
        body: JSON.stringify({ dismissal_date: dismissalDate }),
      })
      setMasters((current) => current.map((master) => (master.id === masterId ? updatedMaster : master)))
      setDismissalDates((current) => ({ ...current, [masterId]: updatedMaster.dismissal_date ?? dismissalDate }))
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось уволить мастера')
    } finally {
      setPendingDismissalMasterId('')
    }
  }

  async function handleDeleteMaster(masterId: string) {
    const targetMaster = masters.find((master) => master.id === masterId)
    const confirmed = window.confirm(`Удалить мастера «${targetMaster?.full_name ?? 'без имени'}»?`)
    if (!confirmed) return

    setError('')

    try {
      await apiRequest(`/api/v1/masters/${masterId}`, { method: 'DELETE' })
      setMasters((current) => current.filter((master) => master.id !== masterId))
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось удалить мастера')
    }
  }

  return (
    <AdminLayout
      title="Мастера"
      subtitle="Управляйте составом сотрудников, датами увольнения и внутренней Telegram-привязкой без показа идентификаторов в интерфейсе."
    >
      {error ? <div className="error-banner page-error">{error}</div> : null}

      <section className="content-grid">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Добавить мастера</h2>
              <p className="subtitle">Создайте карточку мастера без отображения внутренних Telegram-идентификаторов в интерфейсе.</p>
            </div>
          </div>

          <form className="stack-form" onSubmit={handleCreateMaster}>
            <label>
              ФИО мастера
              <input value={masterName} onChange={(event) => setMasterName(event.target.value)} required />
            </label>
            <button type="submit">Добавить мастера</button>
          </form>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Список мастеров</h2>
              <p className="subtitle">Увольняйте сотрудников с конкретной даты и сохраняйте историю уже выполненных работ.</p>
            </div>
          </div>

          <div className="list">
            {masters.map((master) => {
              const isPendingDismissal = pendingDismissalMasterId === master.id
              const dismissalDate = dismissalDates[master.id] ?? master.dismissal_date ?? ''

              return (
                <article key={master.id} className="list-item master-card-row">
                  <div>
                    <strong>{master.full_name}</strong>
                    <p className="subtitle">
                      {master.dismissal_date ? `Дата увольнения: ${master.dismissal_date}` : 'Дата увольнения не указана'}
                    </p>
                  </div>
                  <div className="master-card-actions">
                    <span className={master.is_active ? 'badge success' : 'badge'}>
                      {master.is_active ? 'Активен' : 'Уволен'}
                    </span>
                    <label>
                      Дата увольнения
                      <input
                        type="date"
                        value={dismissalDate}
                        disabled={!master.is_active || isPendingDismissal}
                        onChange={(event) => setDismissalDates((current) => ({ ...current, [master.id]: event.target.value }))}
                      />
                    </label>
                    <button
                      className="secondary-button"
                      type="button"
                      disabled={!master.is_active || isPendingDismissal}
                      onClick={() => void handleDismissMaster(master.id)}
                    >
                      Уволить с даты
                    </button>
                    <button className="danger-button" type="button" onClick={() => void handleDeleteMaster(master.id)}>
                      Удалить
                    </button>
                  </div>
                </article>
              )
            })}
            {!masters.length && !loading ? <p className="empty-state">Мастера пока не добавлены.</p> : null}
            {loading ? <p className="empty-state">Загрузка мастеров...</p> : null}
          </div>
        </section>
      </section>
    </AdminLayout>
  )
}
