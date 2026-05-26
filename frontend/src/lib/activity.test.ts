import assert from 'node:assert/strict'
import test from 'node:test'

import { parseActivityEvents } from './activity'

test('parseActivityEvents returns typed activity feed', () => {
  const payload = parseActivityEvents([
    {
      id: 'event-1',
      event_type: 'task_created',
      source: 'admin_ui',
      created_at: '2026-05-21T09:30:00',
      description: 'Создана задача «Замена масла»',
      master: {
        id: 'master-1',
        full_name: 'Иван Петров',
        telegram_user_id: '1001',
        is_active: true,
        dismissal_date: '2026-05-22',
      },
      task_id: 'task-1',
    },
  ])

  assert.equal(payload.length, 1)
  assert.equal(payload[0]?.master?.full_name, 'Иван Петров')
  assert.equal(payload[0]?.master?.dismissal_date, '2026-05-22')
  assert.equal(payload[0]?.event_type, 'task_created')
})

test('parseActivityEvents accepts event without assigned master', () => {
  const payload = parseActivityEvents([
    {
      id: 'event-1',
      event_type: 'task_unassigned',
      source: 'admin_ui',
      created_at: '2026-05-21T09:30:00',
      description: 'Задача снята с мастера',
      master: null,
      task_id: 'task-1',
    },
  ])

  assert.equal(payload[0]?.master, null)
  assert.equal(payload[0]?.event_type, 'task_unassigned')
})

test('parseActivityEvents throws on malformed nested master payload', () => {
  assert.throws(
    () =>
      parseActivityEvents([
        {
          id: 'event-1',
          event_type: 'task_created',
          source: 'admin_ui',
          created_at: '2026-05-21T09:30:00',
          description: 'Создана задача',
          master: { id: 'master-1', full_name: 'Иван Петров' },
          task_id: 'task-1',
        },
      ]),
    /некорректный журнал активности/i,
  )
})

test('parseActivityEvents throws on malformed scalar fields', () => {
  assert.throws(
    () =>
      parseActivityEvents([
        {
          id: 'event-1',
          event_type: 'task_created',
          source: 'admin_ui',
          created_at: 123,
          description: 'Создана задача',
          master: null,
          task_id: null,
        },
      ]),
    /некорректный журнал активности/i,
  )
})
