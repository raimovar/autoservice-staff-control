export type Master = {
  id: string
  full_name: string
  telegram_user_id: string | null
  is_active: boolean
  dismissal_date?: string | null
}

export type TaskStatus = 'planned' | 'in_progress' | 'completed'

export type DashboardMasterTask = {
  id: string
  title: string
  description: string
  status: TaskStatus
  work_date: string
  client_name?: string | null
  vehicle_plate?: string | null
  client_phone?: string | null
}

export type DashboardMasterCard = {
  master: Master
  tasks: DashboardMasterTask[]
}

export type DashboardSummary = {
  date: string
  masters_total: number
  tasks_total: number
  planned_total: number
  in_progress_total: number
  completed_total: number
  masters: DashboardMasterCard[]
}

export type MasterStatusMeta = {
  label: string
  badgeClass: string
}

export function getMasterStatusMeta(master: Master): MasterStatusMeta {
  if (master.dismissal_date) {
    return { label: `Уволен с ${master.dismissal_date}`, badgeClass: 'badge' }
  }

  return master.is_active ? { label: 'Активен', badgeClass: 'badge success' } : { label: 'Неактивен', badgeClass: 'badge' }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isTaskStatus(value: unknown): value is TaskStatus {
  return value === 'planned' || value === 'in_progress' || value === 'completed'
}

function validateDashboardMaster(master: unknown): asserts master is Master {
  if (!isRecord(master)) {
    throw new Error('Сервер вернул повреждённую сводку dashboard. Требуется обновление backend.')
  }

  if (
    typeof master.id !== 'string'
    || typeof master.full_name !== 'string'
    || typeof master.is_active !== 'boolean'
    || !(typeof master.telegram_user_id === 'string' || master.telegram_user_id === null)
    || !(typeof master.dismissal_date === 'string' || master.dismissal_date === null || typeof master.dismissal_date === 'undefined')
  ) {
    throw new Error('Сервер вернул повреждённую сводку dashboard. Требуется обновление backend.')
  }
}

function validateDashboardTask(task: unknown): asserts task is DashboardMasterTask {
  if (!isRecord(task)) {
    throw new Error('Сервер вернул повреждённую сводку dashboard. Требуется обновление backend.')
  }

  if (
    typeof task.id !== 'string'
    || typeof task.title !== 'string'
    || typeof task.description !== 'string'
    || !isTaskStatus(task.status)
    || typeof task.work_date !== 'string'
    || !(typeof task.client_name === 'string' || task.client_name === null || typeof task.client_name === 'undefined')
    || !(typeof task.vehicle_plate === 'string' || task.vehicle_plate === null || typeof task.vehicle_plate === 'undefined')
    || !(typeof task.client_phone === 'string' || task.client_phone === null || typeof task.client_phone === 'undefined')
  ) {
    throw new Error('Сервер вернул повреждённую сводку dashboard. Требуется обновление backend.')
  }
}

export function parseDashboardSummary(payload: unknown): DashboardSummary {
  if (!isRecord(payload)) {
    throw new Error('Сервер вернул некорректную сводку dashboard. Повторите попытку после обновления backend.')
  }

  if (
    typeof payload.date !== 'string'
    || typeof payload.masters_total !== 'number'
    || typeof payload.tasks_total !== 'number'
    || typeof payload.planned_total !== 'number'
    || typeof payload.in_progress_total !== 'number'
    || typeof payload.completed_total !== 'number'
    || !Array.isArray(payload.masters)
  ) {
    throw new Error('Сервер вернул устаревший формат сводки dashboard. Требуется обновление backend.')
  }

  for (const card of payload.masters) {
    if (!isRecord(card) || !Array.isArray(card.tasks)) {
      throw new Error('Сервер вернул повреждённую сводку dashboard. Требуется обновление backend.')
    }

    validateDashboardMaster(card.master)
    for (const task of card.tasks) validateDashboardTask(task)
  }

  return payload as DashboardSummary
}
