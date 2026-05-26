import assert from 'node:assert/strict'
import test from 'node:test'

import type { Master } from './dashboard'
import { formatReportMasterOptionLabel, getLocalTodayDate, parseMasterReport, validateReportDateRange } from './reports'

const dismissedMaster: Master = {
  id: 'master-2',
  full_name: 'Сергей Петров',
  telegram_user_id: null,
  is_active: false,
  dismissal_date: '2026-05-22',
}

test('getLocalTodayDate uses provided local timezone offset instead of UTC boundary', () => {
  assert.equal(getLocalTodayDate(new Date('2026-05-22T04:30:00Z'), 300), '2026-05-21')
})

test('formatReportMasterOptionLabel shows dismissed status', () => {
  assert.equal(formatReportMasterOptionLabel(dismissedMaster), 'Сергей Петров (Уволен с 2026-05-22)')
})

test('parseMasterReport returns typed report payload', () => {
  const payload = parseMasterReport({
    master: {
      id: 'master-1',
      full_name: 'Иван Петров',
      telegram_user_id: '1001',
      is_active: true,
      dismissal_date: '2026-05-22',
    },
    period: {
      date_from: '2026-05-20',
      date_to: '2026-05-21',
    },
    summary: {
      total: 2,
      planned: 1,
      in_progress: 0,
      completed: 1,
    },
    tasks: [
      {
        id: 'task-1',
        master_id: 'master-1',
        title: 'Замена масла',
        description: 'ТО',
        status: 'planned',
        work_date: '2026-05-20',
        client_name: 'Алексей Смирнов',
        vehicle_plate: 'A123AA123',
        client_phone: '+79990000000',
        master: {
          id: 'master-1',
          full_name: 'Иван Петров',
          telegram_user_id: '1001',
          is_active: true,
          dismissal_date: '2026-05-22',
        },
      },
    ],
  })

  assert.equal(payload.master.full_name, 'Иван Петров')
  assert.equal(payload.master.dismissal_date, '2026-05-22')
  assert.equal(payload.summary.total, 2)
  assert.equal(payload.tasks[0]?.title, 'Замена масла')
})

test('parseMasterReport accepts completed task without assigned master', () => {
  const payload = parseMasterReport({
    master: {
      id: 'master-1',
      full_name: 'Иван Петров',
      telegram_user_id: '1001',
      is_active: false,
      dismissal_date: '2026-05-22',
    },
    period: {
      date_from: '2026-05-20',
      date_to: '2026-05-21',
    },
    summary: {
      total: 1,
      planned: 0,
      in_progress: 0,
      completed: 1,
    },
    tasks: [
      {
        id: 'task-1',
        master_id: null,
        title: 'Замена масла',
        description: 'ТО',
        status: 'completed',
        work_date: '2026-05-20',
        client_name: 'Алексей Смирнов',
        vehicle_plate: 'A123AA123',
        client_phone: '+799****0000',
        master: null,
      },
    ],
  })

  assert.equal(payload.tasks[0]?.master_id, null)
  assert.equal(payload.tasks[0]?.master, null)
})

test('parseMasterReport throws on malformed nested task payload', () => {
  assert.throws(
    () =>
      parseMasterReport({
        master: {
          id: 'master-1',
          full_name: 'Иван Петров',
          telegram_user_id: '1001',
          is_active: true,
          dismissal_date: null,
        },
        period: {
          date_from: '2026-05-20',
          date_to: '2026-05-21',
        },
        summary: {
          total: 1,
          planned: 1,
          in_progress: 0,
          completed: 0,
        },
        tasks: [{ id: 'task-1', title: 'Замена масла' }],
      }),
    /некорректный отчёт по мастеру/i,
  )
})

test('validateReportDateRange rejects inverted period', () => {
  assert.throws(() => validateReportDateRange('2026-05-22', '2026-05-21'), /Дата «от» не может быть позже даты «до»/i)
})

test('parseMasterReport throws on malformed dismissed master payload', () => {
  assert.throws(
    () =>
      parseMasterReport({
        master: {
          id: 'master-1',
          full_name: 123,
          telegram_user_id: '1001',
          is_active: false,
          dismissal_date: '2026-05-22',
        },
        period: {
          date_from: '2026-05-20',
          date_to: '2026-05-21',
        },
        summary: {
          total: 1,
          planned: 0,
          in_progress: 0,
          completed: 1,
        },
        tasks: [],
      }),
    /некорректный отчёт по мастеру/i,
  )
})

test('parseMasterReport throws when master payload is missing', () => {
  assert.throws(
    () =>
      parseMasterReport({
        period: {
          date_from: '2026-05-20',
          date_to: '2026-05-21',
        },
        summary: {
          total: 1,
          planned: 1,
          in_progress: 0,
          completed: 0,
        },
        tasks: [],
      }),
    /некорректный отчёт по мастеру/i,
  )
})

test('parseMasterReport throws on malformed period payload', () => {
  assert.throws(
    () =>
      parseMasterReport({
        master: dismissedMaster,
        period: {
          date_from: '2026-05-20',
          date_to: 123,
        },
        summary: {
          total: 1,
          planned: 0,
          in_progress: 0,
          completed: 1,
        },
        tasks: [],
      }),
    /некорректный отчёт по мастеру/i,
  )
})

test('parseMasterReport throws on malformed task status', () => {
  assert.throws(
    () =>
      parseMasterReport({
        master: dismissedMaster,
        period: {
          date_from: '2026-05-20',
          date_to: '2026-05-21',
        },
        summary: {
          total: 1,
          planned: 0,
          in_progress: 0,
          completed: 1,
        },
        tasks: [
          {
            id: 'task-1',
            master_id: null,
            title: 'Замена масла',
            description: 'ТО',
            status: 'archived',
            work_date: '2026-05-20',
            master: null,
          },
        ],
      }),
    /некорректный отчёт по мастеру/i,
  )
})

test('parseMasterReport accepts omitted optional client fields', () => {
  const payload = parseMasterReport({
    master: dismissedMaster,
    period: {
      date_from: '2026-05-20',
      date_to: '2026-05-21',
    },
    summary: {
      total: 1,
      planned: 0,
      in_progress: 0,
      completed: 1,
    },
    tasks: [
      {
        id: 'task-1',
        master_id: null,
        title: 'Замена масла',
        description: 'ТО',
        status: 'completed',
        work_date: '2026-05-20',
        master: null,
      },
    ],
  })

  assert.equal(payload.tasks[0]?.client_name, null)
  assert.equal(payload.tasks[0]?.client_phone, null)
  assert.equal(payload.tasks[0]?.vehicle_plate, null)
})

test('parseMasterReport throws on malformed summary payload', () => {
  assert.throws(
    () =>
      parseMasterReport({
        master: {
          id: 'master-1',
          full_name: 'Иван Петров',
          telegram_user_id: '1001',
          is_active: true,
          dismissal_date: null,
        },
        period: {
          date_from: '2026-05-20',
          date_to: '2026-05-21',
        },
        summary: {
          total: '2',
          planned: 1,
          in_progress: 0,
          completed: 1,
        },
        tasks: [],
      }),
    /некорректный отчёт по мастеру/i,
  )
})
