import assert from 'node:assert/strict'
import test from 'node:test'

import type { Master, TaskStatus } from './dashboard'
import { buildTaskBoard, createTaskReassignmentPayload, getTaskBoardMasterStatusMeta, type TaskBoardTask } from './tasks-board'

type Task = TaskBoardTask & {
  status: TaskStatus
  work_date: string
  master: Master | null
}

const masters: Master[] = [
  {
    id: 'master-1',
    full_name: 'Иван Петров',
    telegram_user_id: '1001',
    is_active: true,
    dismissal_date: null,
  },
  {
    id: 'master-2',
    full_name: 'Анна Смирнова',
    telegram_user_id: '1002',
    is_active: true,
    dismissal_date: null,
  },
]

const dismissedMaster: Master = {
  id: 'master-3',
  full_name: 'Сергей Петров',
  telegram_user_id: null,
  is_active: false,
  dismissal_date: '2026-05-21',
}

const tasks: Task[] = [
  {
    id: 'task-1',
    master_id: 'master-1',
    title: 'Диагностика',
    description: 'Проверить ходовую',
    status: 'planned',
    work_date: '2026-05-23',
    client_name: 'Клиент 1',
    vehicle_plate: 'А123АА',
    client_phone: '+79990000001',
    master: masters[0],
  },
  {
    id: 'task-2',
    master_id: 'master-2',
    title: 'Замена масла',
    description: 'Сделать ТО',
    status: 'in_progress',
    work_date: '2026-05-23',
    client_name: 'Клиент 2',
    vehicle_plate: 'В456ВВ',
    client_phone: '+79990000002',
    master: masters[1],
  },
]

test('buildTaskBoard groups tasks by master and preserves empty masters', () => {
  const board = buildTaskBoard({ masters, tasks })

  assert.equal(board.length, 3)
  assert.equal(board[0]?.master.full_name, 'Иван Петров')
  assert.equal(board[0]?.tasks.map((task) => task.id).join(','), 'task-1')
  assert.equal(board[1]?.master.full_name, 'Анна Смирнова')
  assert.equal(board[1]?.tasks.map((task) => task.id).join(','), 'task-2')
  assert.equal(board[2]?.master.full_name, 'Без мастера')
  assert.equal(board[2]?.tasks.length, 0)
})

test('buildTaskBoard filters to selected master when requested', () => {
  const board = buildTaskBoard({ masters, tasks, selectedMasterId: 'master-2' })

  assert.equal(board.length, 2)
  assert.equal(board[0]?.master.id, 'master-2')
  assert.equal(board[0]?.tasks[0]?.id, 'task-2')
  assert.equal(board[1]?.master.full_name, 'Без мастера')
})

test('createTaskReassignmentPayload returns payload for valid cross-master drop', () => {
  assert.deepEqual(
    createTaskReassignmentPayload({
      draggedTaskId: 'task-1',
      sourceMasterId: 'master-1',
      targetMasterId: 'master-2',
    }),
    {
      taskId: 'task-1',
      payload: { master_id: 'master-2' },
    },
  )
})

test('buildTaskBoard groups unassigned tasks into dedicated column', () => {
  const board = buildTaskBoard({
    masters,
    tasks: [
      ...tasks,
      {
        id: 'task-3',
        master_id: null,
        title: 'Ожидает назначения',
        description: 'Подобрать исполнителя',
        status: 'planned',
        work_date: '2026-05-23',
        client_name: 'Клиент 3',
        vehicle_plate: 'С789СС',
        client_phone: '+799****0003',
        master: null,
      },
    ],
  })

  assert.equal(board.length, 3)
  assert.equal(board[2]?.master.full_name, 'Без мастера')
  assert.equal(board[2]?.tasks.map((task) => task.id).join(','), 'task-3')
})

test('getTaskBoardMasterStatusMeta returns dismissed master label', () => {
  const meta = getTaskBoardMasterStatusMeta(dismissedMaster)

  assert.equal(meta.label, 'Уволен с 2026-05-21')
  assert.equal(meta.badgeClass, 'badge')
})

test('createTaskReassignmentPayload supports unassign and ignores same-column drops', () => {
  assert.deepEqual(
    createTaskReassignmentPayload({
      draggedTaskId: 'task-1',
      sourceMasterId: 'master-1',
      targetMasterId: null,
    }),
    {
      taskId: 'task-1',
      payload: { master_id: null },
    },
  )

  assert.equal(
    createTaskReassignmentPayload({
      draggedTaskId: 'task-1',
      sourceMasterId: 'master-1',
      targetMasterId: 'master-1',
    }),
    null,
  )

  assert.equal(
    createTaskReassignmentPayload({
      draggedTaskId: '',
      sourceMasterId: 'master-1',
      targetMasterId: 'master-2',
    }),
    null,
  )
})
