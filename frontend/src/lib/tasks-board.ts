import type { Master, TaskStatus } from './dashboard'

export type MasterStatusMeta = {
  label: string
  badgeClass: string
}

export function getTaskBoardMasterStatusMeta(master: Master): MasterStatusMeta {
  if (master.dismissal_date) {
    return { label: `Уволен с ${master.dismissal_date}`, badgeClass: 'badge' }
  }

  return master.is_active ? { label: 'Активен', badgeClass: 'badge success' } : { label: 'Неактивен', badgeClass: 'badge' }
}

export const UNASSIGNED_MASTER_ID = '__unassigned__'

export type TaskBoardTask = {
  id: string
  master_id: string | null
  title: string
  description: string
  status: TaskStatus
  work_date: string
  client_name?: string | null
  vehicle_plate?: string | null
  client_phone?: string | null
}

export type TaskBoardColumn<T extends TaskBoardTask = TaskBoardTask> = {
  master: Master
  tasks: T[]
}

function createUnassignedMaster(): Master {
  return {
    id: UNASSIGNED_MASTER_ID,
    full_name: 'Без мастера',
    telegram_user_id: null,
    is_active: false,
    dismissal_date: null,
  }
}

export function buildTaskBoard<T extends TaskBoardTask>({
  masters,
  tasks,
  selectedMasterId,
}: {
  masters: Master[]
  tasks: T[]
  selectedMasterId?: string
}): TaskBoardColumn<T>[] {
  const unassignedColumn: TaskBoardColumn<T> = {
    master: createUnassignedMaster(),
    tasks: tasks.filter((task) => task.master_id === null),
  }

  if (selectedMasterId === UNASSIGNED_MASTER_ID) {
    return [unassignedColumn]
  }

  const visibleMasters = selectedMasterId ? masters.filter((master) => master.id === selectedMasterId) : masters
  const columns = visibleMasters.map((master) => ({
    master,
    tasks: tasks.filter((task) => task.master_id === master.id),
  }))

  return [...columns, unassignedColumn]
}

export function createTaskReassignmentPayload({
  draggedTaskId,
  sourceMasterId,
  targetMasterId,
}: {
  draggedTaskId: string
  sourceMasterId: string | null
  targetMasterId: string | null
}): { taskId: string; payload: { master_id: string | null } } | null {
  if (!draggedTaskId || sourceMasterId === targetMasterId) {
    return null
  }

  return {
    taskId: draggedTaskId,
    payload: {
      master_id: targetMasterId,
    },
  }
}
