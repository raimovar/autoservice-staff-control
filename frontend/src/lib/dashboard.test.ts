import assert from 'node:assert/strict'
import test from 'node:test'

import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'

import { DashboardMastersGrid } from '../pages/DashboardPage'
import { getMasterStatusMeta, parseDashboardSummary, type DashboardSummary } from './dashboard'

test('parseDashboardSummary throws on legacy backend payload shape', () => {
  assert.throws(
    () =>
      parseDashboardSummary({
        employees_total: 0,
        work_orders_open: 0,
        work_items_in_progress: 0,
        overdue_items: 0,
        environment: 'production',
      }),
    /устаревший формат сводки dashboard/i,
  )
})

test('getMasterStatusMeta returns dismissed master label', () => {
  const meta = getMasterStatusMeta({
    id: 'master-2',
    full_name: 'Сергей Иванов',
    telegram_user_id: null,
    is_active: false,
    dismissal_date: '2026-05-18',
  })

  assert.equal(meta.label, 'Уволен с 2026-05-18')
  assert.equal(meta.badgeClass, 'badge')
})

test('DashboardMastersGrid renders dismissed master card', () => {
  const summary: DashboardSummary = {
    date: '2026-05-20',
    masters_total: 1,
    tasks_total: 1,
    planned_total: 0,
    in_progress_total: 1,
    completed_total: 0,
    masters: [
      {
        master: {
          id: 'master-2',
          full_name: 'Сергей Иванов',
          telegram_user_id: null,
          is_active: false,
          dismissal_date: '2026-05-18',
        },
        tasks: [
          {
            id: 'task-1',
            title: 'Замена масла',
            description: 'Сменить масло',
            status: 'in_progress',
            work_date: '2026-05-20',
            client_name: 'Ирина',
            vehicle_plate: 'A123BC77',
            client_phone: null,
          },
        ],
      },
    ],
  }

  const html = renderToStaticMarkup(React.createElement(DashboardMastersGrid, { summary }))

  assert.match(html, /Сергей Иванов/)
  assert.match(html, /Дата увольнения: 2026-05-18/)
  assert.match(html, /Уволен с 2026-05-18/)
})

test('parseDashboardSummary rejects malformed nested payload', () => {
  assert.throws(
    () =>
      parseDashboardSummary({
        date: '2026-05-20',
        masters_total: 1,
        tasks_total: 1,
        planned_total: 0,
        in_progress_total: 1,
        completed_total: 0,
        masters: [{ master: null, tasks: [] }],
      }),
    /повреждённую сводку dashboard/i,
  )
})

test('parseDashboardSummary rejects malformed nested master fields', () => {
  assert.throws(
    () =>
      parseDashboardSummary({
        date: '2026-05-20',
        masters_total: 1,
        tasks_total: 1,
        planned_total: 0,
        in_progress_total: 1,
        completed_total: 0,
        masters: [{ master: { id: 'm-1', full_name: 123, telegram_user_id: null, is_active: true, dismissal_date: null }, tasks: [] }],
      }),
    /повреждённую сводку dashboard/i,
  )
})

test('parseDashboardSummary rejects malformed nested task fields', () => {
  assert.throws(
    () =>
      parseDashboardSummary({
        date: '2026-05-20',
        masters_total: 1,
        tasks_total: 1,
        planned_total: 0,
        in_progress_total: 1,
        completed_total: 0,
        masters: [{ master: { id: 'm-1', full_name: 'Сергей', telegram_user_id: null, is_active: true, dismissal_date: null }, tasks: [{ id: 't-1', title: 'x', description: 'y', status: 'wrong', work_date: '2026-05-20' }] }],
      }),
    /повреждённую сводку dashboard/i,
  )
})

test('parseDashboardSummary returns typed stage-2 payload', () => {
  const payload = parseDashboardSummary({
    date: '2026-05-20',
    masters_total: 2,
    tasks_total: 3,
    planned_total: 1,
    in_progress_total: 1,
    completed_total: 1,
    masters: [
      {
        master: {
          id: 'master-1',
          full_name: 'Иван Петров',
          telegram_user_id: '1001',
          is_active: true,
          dismissal_date: null,
        },
        tasks: [],
      },
    ],
  })

  assert.equal(payload.date, '2026-05-20')
  assert.equal(payload.masters_total, 2)
  assert.equal(payload.masters[0]?.master.full_name, 'Иван Петров')
})
