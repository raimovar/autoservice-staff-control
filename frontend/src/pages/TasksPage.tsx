import { DragEvent, FormEvent, useEffect, useMemo, useState } from 'react'

import { AdminLayout } from '../components/AdminLayout'
import { apiRequest, AuthRequiredError } from '../lib/api'
import { type Master, type TaskStatus } from '../lib/dashboard'
import { buildTaskBoard, createTaskReassignmentPayload, getTaskBoardMasterStatusMeta, UNASSIGNED_MASTER_ID, type TaskBoardTask } from '../lib/tasks-board'

type Task = TaskBoardTask & {
  status: TaskStatus
  work_date: string
  master: Master | null
}

function getTodayDate(): string {
  return new Date().toISOString().slice(0, 10)
}

const statusLabels: Record<TaskStatus, string> = {
  planned: 'Планируется',
  in_progress: 'В работе',
  completed: 'Выполнил',
}

export function TasksPage() {
  const [masters, setMasters] = useState<Master[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedMasterId, setSelectedMasterId] = useState('')
  const [selectedWorkDate, setSelectedWorkDate] = useState(getTodayDate())
  const [taskTitle, setTaskTitle] = useState('')
  const [taskDescription, setTaskDescription] = useState('')
  const [taskStatus, setTaskStatus] = useState<TaskStatus>('planned')
  const [taskMasterId, setTaskMasterId] = useState('')
  const [taskWorkDate, setTaskWorkDate] = useState(getTodayDate())
  const [clientName, setClientName] = useState('')
  const [vehiclePlate, setVehiclePlate] = useState('')
  const [clientPhone, setClientPhone] = useState('')
  const [draggedTaskId, setDraggedTaskId] = useState('')
  const [dragSourceMasterId, setDragSourceMasterId] = useState<string | null>(null)
  const [dropTargetMasterId, setDropTargetMasterId] = useState<string | null>(null)
  const [pendingTaskId, setPendingTaskId] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const canCreateTasks = masters.some((master) => master.is_active)
  const activeMasters = masters.filter((master) => master.is_active)
  const assignableMastersByTask = useMemo(() => {
    const map = new Map<string, Master>()

    for (const master of activeMasters) {
      map.set(master.id, master)
    }

    for (const task of tasks) {
      if (task.master && task.master_id) {
        map.set(task.master_id, task.master)
      }
    }

    return map
  }, [activeMasters, tasks])
  const taskBoard = useMemo(
    () => buildTaskBoard({ masters, tasks, selectedMasterId: selectedMasterId || undefined }),
    [masters, tasks, selectedMasterId],
  )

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

  async function loadData(masterId?: string, workDate?: string) {
    try {
      setLoading(true)
      setError('')

      const params = new URLSearchParams()
      if (masterId && masterId !== UNASSIGNED_MASTER_ID) params.set('master_id', masterId)
      if (workDate) params.set('work_date', workDate)
      const tasksPath = params.size ? `/api/v1/tasks?${params.toString()}` : '/api/v1/tasks'

      const [mastersPayload, tasksPayload] = await Promise.all([
        apiRequest<Master[]>('/api/v1/masters'),
        apiRequest<Task[]>(tasksPath),
      ])
      setMasters(mastersPayload)
      setTasks(masterId === UNASSIGNED_MASTER_ID ? tasksPayload.filter((task) => task.master_id === null) : tasksPayload)
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось загрузить данные')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData(selectedMasterId || undefined, selectedWorkDate)
  }, [selectedMasterId, selectedWorkDate])

  useEffect(() => {
    if (!taskMasterId && activeMasters[0]) {
      setTaskMasterId(activeMasters[0].id)
      return
    }

    if (taskMasterId && taskMasterId !== UNASSIGNED_MASTER_ID && !activeMasters.some((master) => master.id === taskMasterId)) {
      setTaskMasterId(activeMasters[0]?.id ?? '')
    }
  }, [activeMasters, taskMasterId])

  useEffect(() => {
    if (selectedMasterId && selectedMasterId !== UNASSIGNED_MASTER_ID && !masters.some((master) => master.id === selectedMasterId)) {
      setSelectedMasterId('')
    }
  }, [masters, selectedMasterId])

  async function handleCreateTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')

    try {
      await apiRequest('/api/v1/tasks', {
        method: 'POST',
        body: JSON.stringify({
          master_id: taskMasterId || null,
          title: taskTitle,
          description: taskDescription,
          status: taskStatus,
          work_date: taskWorkDate,
          client_name: clientName || null,
          vehicle_plate: vehiclePlate || null,
          client_phone: clientPhone || null,
        }),
      })
      setTaskTitle('')
      setTaskDescription('')
      setTaskStatus('planned')
      setTaskWorkDate(selectedWorkDate)
      setClientName('')
      setVehiclePlate('')
      setClientPhone('')
      await loadData(selectedMasterId || undefined, selectedWorkDate)
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось создать задачу')
    }
  }

  async function updateTask(taskId: string, payload: { status?: TaskStatus; master_id?: string | null }) {
    setError('')
    setPendingTaskId(taskId)

    try {
      const updated = await apiRequest<Task>(`/api/v1/tasks/${taskId}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      })
      setTasks((current) => current.map((task) => (task.id === taskId ? updated : task)))
    } catch (err) {
      if (handleAuthError(err)) return
      setError(err instanceof Error ? err.message : 'Не удалось обновить задачу')
    } finally {
      setPendingTaskId('')
    }
  }

  async function handleStatusChange(taskId: string, status: TaskStatus) {
    await updateTask(taskId, { status })
  }

  async function handleMasterChange(taskId: string, masterId: string) {
    await updateTask(taskId, { master_id: masterId || null })
  }

  function handleTaskDragStart(taskId: string, masterId: string | null) {
    setDraggedTaskId(taskId)
    setDragSourceMasterId(masterId)
    setDropTargetMasterId(null)
    setError('')
  }

  function handleTaskDragEnd() {
    setDraggedTaskId('')
    setDragSourceMasterId(null)
    setDropTargetMasterId(null)
  }

  function handleColumnDragOver(event: DragEvent<HTMLElement>, masterId: string | null) {
    if (!draggedTaskId || pendingTaskId) return
    event.preventDefault()
    if (dropTargetMasterId !== masterId) {
      setDropTargetMasterId(masterId)
    }
  }

  async function handleColumnDrop(masterId: string | null) {
    const reassignment = createTaskReassignmentPayload({
      draggedTaskId,
      sourceMasterId: dragSourceMasterId,
      targetMasterId: masterId,
    })

    handleTaskDragEnd()
    if (!reassignment) return

    await updateTask(reassignment.taskId, reassignment.payload)
  }

  return (
    <AdminLayout
      title="Работы"
      subtitle="Отдельный раздел управления задачами, назначением, снятием назначения и статусами работ."
    >
      {error ? <div className="error-banner page-error">{error}</div> : null}

      <section className="content-grid">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Создать задачу</h2>
              <p className="subtitle">Администратор может сразу назначить задачу активному мастеру или оставить без мастера.</p>
            </div>
            <label className="filter filter-compact">
              Рабочая дата
              <input type="date" value={selectedWorkDate} onChange={(event) => setSelectedWorkDate(event.target.value)} />
            </label>
          </div>

          <form className="stack-form" onSubmit={handleCreateTask}>
            <label>
              Мастер
              <select value={taskMasterId} onChange={(event) => setTaskMasterId(event.target.value)}>
                <option value="">Без мастера</option>
                {activeMasters.map((master) => (
                  <option key={master.id} value={master.id}>
                    {master.full_name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Название задачи
              <input value={taskTitle} onChange={(event) => setTaskTitle(event.target.value)} required />
            </label>
            <label>
              Описание
              <textarea value={taskDescription} onChange={(event) => setTaskDescription(event.target.value)} required />
            </label>
            <div className="inline-grid">
              <label>
                Статус
                <select value={taskStatus} onChange={(event) => setTaskStatus(event.target.value as TaskStatus)}>
                  <option value="planned">Планируется</option>
                  <option value="in_progress">В работе</option>
                  <option value="completed">Выполнил</option>
                </select>
              </label>
              <label>
                Дата работы
                <input type="date" value={taskWorkDate} onChange={(event) => setTaskWorkDate(event.target.value)} required />
              </label>
            </div>
            <label>
              Клиент
              <input value={clientName} onChange={(event) => setClientName(event.target.value)} />
            </label>
            <label>
              Номер автомобиля
              <input value={vehiclePlate} onChange={(event) => setVehiclePlate(event.target.value)} />
            </label>
            <label>
              Телефон клиента
              <input value={clientPhone} onChange={(event) => setClientPhone(event.target.value)} />
            </label>
            <button type="submit" disabled={!canCreateTasks && taskMasterId !== ''}>Создать задачу</button>
          </form>
        </section>
      </section>

      <section className="panel">
        <div className="panel-header tasks-header">
          <div>
            <h2>Задачи мастеров</h2>
            <p className="subtitle">Следите за загрузкой, уволенными мастерами и работами без назначения за {selectedWorkDate}.</p>
          </div>

          <div className="tasks-filters">
            <label className="filter">
              Фильтр по мастеру
              <select value={selectedMasterId} onChange={(event) => setSelectedMasterId(event.target.value)}>
                <option value="">Все мастера</option>
                <option value={UNASSIGNED_MASTER_ID}>Без мастера</option>
                {masters.map((master) => (
                  <option key={master.id} value={master.id}>
                    {master.full_name}
                  </option>
                ))}
              </select>
            </label>
            <label className="filter">
              Дата работ
              <input type="date" value={selectedWorkDate} onChange={(event) => setSelectedWorkDate(event.target.value)} />
            </label>
          </div>
        </div>

        <div className="task-board">
          {taskBoard.map((column) => {
            const isUnassignedColumn = column.master.id === UNASSIGNED_MASTER_ID
            const columnMasterId = isUnassignedColumn ? null : column.master.id
            const isDropTarget = dropTargetMasterId === columnMasterId && dragSourceMasterId !== columnMasterId

            return (
              <section
                key={column.master.id}
                className={isDropTarget ? 'task-board-column task-board-column-drop-target' : 'task-board-column'}
                onDragOver={(event) => handleColumnDragOver(event, columnMasterId)}
                onDrop={() => void handleColumnDrop(columnMasterId)}
                onDragLeave={() => {
                  if (dropTargetMasterId === columnMasterId) {
                    setDropTargetMasterId(null)
                  }
                }}
              >
                <div className="task-board-column__header">
                  <div>
                    <h3>{column.master.full_name}</h3>
                    <p>
                      {column.master.dismissal_date
                        ? `Дата увольнения: ${column.master.dismissal_date}`
                        : column.tasks.length
                          ? `Задач: ${column.tasks.length}`
                          : 'Свободно — можно перетащить задачу сюда'}
                    </p>
                  </div>
                  <span className={getTaskBoardMasterStatusMeta(column.master).badgeClass}>
                    {isUnassignedColumn ? 'Ожидает назначения' : getTaskBoardMasterStatusMeta(column.master).label}
                  </span>
                </div>

                <div className="task-list task-board-column__tasks">
                  {column.tasks.map((task) => {
                    const isDragging = draggedTaskId === task.id
                    const isPending = pendingTaskId === task.id

                    return (
                      <article
                        key={task.id}
                        className={isDragging ? 'task-card task-card-dragging' : 'task-card'}
                        draggable={!isPending}
                        onDragStart={() => handleTaskDragStart(task.id, task.master_id)}
                        onDragEnd={handleTaskDragEnd}
                      >
                        <div className="task-card__header">
                          <div>
                            <h3>{task.title}</h3>
                            <p>{task.description}</p>
                          </div>
                          <span className={`badge badge-${task.status}`}>{statusLabels[task.status]}</span>
                        </div>

                        <div className="task-meta">
                          <span>Мастер: {task.master?.full_name ?? 'Без мастера'}</span>
                          <span>Дата: {task.work_date}</span>
                          <span>Клиент: {task.client_name || '—'}</span>
                          <span>Авто: {task.vehicle_plate || '—'}</span>
                          <span>Телефон: {task.client_phone || '—'}</span>
                        </div>

                        <div className="inline-grid">
                          <label>
                            Назначенный мастер
                            <select
                              value={task.master_id ?? ''}
                              disabled={isPending}
                              onChange={(event) => void handleMasterChange(task.id, event.target.value)}
                            >
                              <option value="">Без мастера</option>
                              {Array.from(assignableMastersByTask.values()).map((master) => {
                                const statusMeta = getTaskBoardMasterStatusMeta(master)
                                return (
                                  <option key={master.id} value={master.id}>
                                    {master.full_name}{master.is_active ? '' : ` (${statusMeta.label})`}
                                  </option>
                                )
                              })}
                            </select>
                          </label>
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={isPending || task.master_id === null}
                            onClick={() => void handleMasterChange(task.id, '')}
                          >
                            Снять назначение
                          </button>
                        </div>

                        <div className="status-actions">
                          {(['planned', 'in_progress', 'completed'] as TaskStatus[]).map((status) => (
                            <button
                              key={status}
                              type="button"
                              disabled={isPending}
                              className={status === task.status ? 'secondary-button active' : 'secondary-button'}
                              onClick={() => void handleStatusChange(task.id, status)}
                            >
                              {statusLabels[status]}
                            </button>
                          ))}
                        </div>
                      </article>
                    )
                  })}
                  {!column.tasks.length && !loading ? <p className="empty-state">На выбранную дату задач нет.</p> : null}
                </div>
              </section>
            )
          })}
          {!taskBoard.length && !loading ? <p className="empty-state">Мастера не найдены.</p> : null}
          {loading ? <p className="empty-state">Загрузка задач...</p> : null}
        </div>
      </section>
    </AdminLayout>
  )
}
