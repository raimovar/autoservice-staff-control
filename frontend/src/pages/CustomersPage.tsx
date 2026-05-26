import { FormEvent, useState } from 'react'

import { AdminLayout } from '../components/AdminLayout'
import { apiRequest, AuthRequiredError } from '../lib/api'
import {
  parseCustomerHistory,
  parseCustomerSearchResults,
  parseVehicleHistory,
  type Customer,
  type CustomerHistory,
  type HistoryTask,
  type VehicleHistory,
} from '../lib/customer-history'

function masterName(task: HistoryTask): string {
  return task.master?.full_name || 'Без мастера'
}

export function CustomersPage() {
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<Customer[]>([])
  const [selectedCustomerHistory, setSelectedCustomerHistory] = useState<CustomerHistory | null>(null)
  const [selectedVehicleHistory, setSelectedVehicleHistory] = useState<VehicleHistory | null>(null)
  const [error, setError] = useState('')
  const [searching, setSearching] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [hasSearched, setHasSearched] = useState(false)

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

  async function handleSearchCustomers(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalizedQuery = searchQuery.trim()
    setError('')
    setSelectedCustomerHistory(null)
    setSelectedVehicleHistory(null)

    if (!normalizedQuery) {
      setSearchResults([])
      setHasSearched(false)
      setError('Введите имя, телефон или госномер для поиска')
      return
    }

    setSearching(true)

    try {
      const payload = await apiRequest<unknown>(`/api/v1/customers/search?q=${encodeURIComponent(normalizedQuery)}`)
      setSearchResults(parseCustomerSearchResults(payload))
      setHasSearched(true)
    } catch (err) {
      if (handleAuthError(err)) return
      setSearchResults([])
      setHasSearched(false)
      setError(err instanceof Error ? err.message : 'Не удалось выполнить поиск')
    } finally {
      setSearching(false)
    }
  }

  async function handleOpenCustomerHistory(customerId: string) {
    setError('')
    setSelectedVehicleHistory(null)
    setHistoryLoading(true)

    try {
      const payload = await apiRequest<unknown>(`/api/v1/customers/${customerId}/history`)
      setSelectedCustomerHistory(parseCustomerHistory(payload))
    } catch (err) {
      if (handleAuthError(err)) return
      setSelectedCustomerHistory(null)
      setError(err instanceof Error ? err.message : 'Не удалось загрузить историю клиента')
    } finally {
      setHistoryLoading(false)
    }
  }

  async function handleOpenVehicleHistory(plateNumber: string) {
    setError('')
    setSelectedCustomerHistory(null)
    setHistoryLoading(true)

    try {
      const payload = await apiRequest<unknown>(`/api/v1/vehicles/${encodeURIComponent(plateNumber)}/history`)
      setSelectedVehicleHistory(parseVehicleHistory(payload))
    } catch (err) {
      if (handleAuthError(err)) return
      setSelectedVehicleHistory(null)
      setError(err instanceof Error ? err.message : 'Не удалось загрузить историю автомобиля')
    } finally {
      setHistoryLoading(false)
    }
  }

  return (
    <AdminLayout
      title="Клиентская база и история обслуживания"
      subtitle="Ищите клиентов по имени, телефону или госномеру и открывайте историю обслуживания по всему сервису."
    >
      {error ? <div className="error-banner page-error">{error}</div> : null}

      <section className="content-grid customers-page-grid">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Поиск клиента / авто</h2>
              <p className="subtitle">Поддерживается поиск по ФИО, телефону и номеру автомобиля.</p>
            </div>
          </div>

          <form className="stack-form" onSubmit={handleSearchCustomers}>
            <label>
              Поисковый запрос
              <input
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="Например Смирнов, 79990000000 или A123AA123"
                required
              />
            </label>
            <button type="submit" disabled={searching}>{searching ? 'Поиск...' : 'Найти'}</button>
          </form>

          <div className="list">
            {searchResults.map((customer) => (
              <article key={customer.id} className="list-item search-result-card">
                <div>
                  <strong>{customer.full_name}</strong>
                  <p>Телефон: {customer.phone}</p>
                  <p>{customer.vehicles.map((vehicle) => vehicle.plate_number).join(', ') || 'Без автомобиля'}</p>
                </div>
                <div className="result-actions">
                  <button className="secondary-button" type="button" onClick={() => void handleOpenCustomerHistory(customer.id)}>
                    История клиента
                  </button>
                  {customer.vehicles.map((vehicle) => (
                    <button
                      key={vehicle.id}
                      className="secondary-button"
                      type="button"
                      onClick={() => void handleOpenVehicleHistory(vehicle.plate_number)}
                    >
                      История авто {vehicle.plate_number}
                    </button>
                  ))}
                </div>
              </article>
            ))}
            {!searchResults.length && !searching && !hasSearched ? <p className="empty-state">Результаты поиска появятся здесь.</p> : null}
            {!searchResults.length && !searching && hasSearched ? <p className="empty-state">Совпадений не найдено.</p> : null}
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>История работ</h2>
              <p className="subtitle">Завершённые работы по выбранному клиенту или автомобилю.</p>
            </div>
          </div>

          {historyLoading ? <p className="empty-state">Загрузка истории...</p> : null}

          {!historyLoading && selectedCustomerHistory ? (
            <div className="history-block">
              <div className="history-summary">
                <strong>{selectedCustomerHistory.customer.full_name}</strong>
                <p>Телефон: {selectedCustomerHistory.customer.phone}</p>
                <p>
                  Автомобили: {selectedCustomerHistory.customer.vehicles.map((vehicle) => vehicle.plate_number).join(', ') || 'не указаны'}
                </p>
                {selectedCustomerHistory.customer.notes ? <p>Комментарий: {selectedCustomerHistory.customer.notes}</p> : null}
              </div>
              <div className="task-list compact-list">
                {selectedCustomerHistory.completed_tasks.map((task) => (
                  <article key={task.id} className="task-card">
                    <div className="task-card__header">
                      <div>
                        <h3>{task.title}</h3>
                        <p>{task.description}</p>
                      </div>
                      <span className={`badge badge-${task.status}`}>Выполнил</span>
                    </div>
                    <div className="task-meta">
                      <span>Мастер: {masterName(task)}</span>
                      <span>Дата: {task.work_date}</span>
                      <span>Авто: {task.vehicle_plate || '—'}</span>
                    </div>
                  </article>
                ))}
                {!selectedCustomerHistory.completed_tasks.length ? <p className="empty-state">Завершённых работ пока нет.</p> : null}
              </div>
            </div>
          ) : null}

          {!historyLoading && selectedVehicleHistory ? (
            <div className="history-block">
              <div className="history-summary">
                <strong>{selectedVehicleHistory.vehicle.plate_number}</strong>
                <p>
                  Автомобиль: {[selectedVehicleHistory.vehicle.brand, selectedVehicleHistory.vehicle.model].filter(Boolean).join(' ') || '—'}
                </p>
                <p>Клиент: {selectedVehicleHistory.customer?.full_name || 'не найден'}</p>
                <p>Телефон: {selectedVehicleHistory.customer?.phone || '—'}</p>
              </div>
              <div className="task-list compact-list">
                {selectedVehicleHistory.completed_tasks.map((task) => (
                  <article key={task.id} className="task-card">
                    <div className="task-card__header">
                      <div>
                        <h3>{task.title}</h3>
                        <p>{task.description}</p>
                      </div>
                      <span className={`badge badge-${task.status}`}>Выполнил</span>
                    </div>
                    <div className="task-meta">
                      <span>Мастер: {masterName(task)}</span>
                      <span>Дата: {task.work_date}</span>
                      <span>Клиент: {task.client_name || '—'}</span>
                    </div>
                  </article>
                ))}
                {!selectedVehicleHistory.completed_tasks.length ? <p className="empty-state">Завершённых работ пока нет.</p> : null}
              </div>
            </div>
          ) : null}

          {!historyLoading && !selectedCustomerHistory && !selectedVehicleHistory ? (
            <p className="empty-state">Откройте историю клиента или автомобиля из результатов поиска.</p>
          ) : null}
        </section>
      </section>
    </AdminLayout>
  )
}
