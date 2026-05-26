import assert from 'node:assert/strict'
import test from 'node:test'

import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'

import { AdminLayout } from './components/AdminLayout'
import { DashboardPage } from './pages/DashboardPage'
import { MastersPage } from './pages/MastersPage'
import { TasksPage } from './pages/TasksPage'
import { CustomersPage } from './pages/CustomersPage'
import { ReportsPage } from './pages/ReportsPage'
import { ActivityPage } from './pages/ActivityPage'

function installLocalStorageMock() {
  const store = new Map<string, string>()
  store.set('autoservice_admin_profile', JSON.stringify({ login: 'admin', full_name: 'Админ' }))
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem(key: string) {
        return store.get(key) ?? null
      },
      setItem(key: string, value: string) {
        store.set(key, value)
      },
      removeItem(key: string) {
        store.delete(key)
      },
    },
  })
}

test('AdminLayout includes dedicated Masters and Tasks navigation entries', () => {
  installLocalStorageMock()

  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(AdminLayout, {
        title: 'Title',
        subtitle: 'Subtitle',
        children: React.createElement('div', undefined, 'content'),
      }),
    ),
  )

  assert.match(html, /Dashboard/)
  assert.match(html, /Мастера/)
  assert.match(html, /Работы/)
})

test('DashboardPage renders dismissed masters status expectations', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(DashboardPage),
    ),
  )

  assert.match(html, /Dashboard по мастерам/)
  assert.match(html, /уволенных мастеров/)
  assert.match(html, /управление мастерами и работами вынесено в отдельные вкладки/i)
})

test('MastersPage renders dedicated master management screen with dismissal controls hidden yet expected by Stage 25', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(MastersPage),
    ),
  )

  assert.match(html, /Мастера/)
  assert.match(html, /Добавить мастера/)
  assert.match(html, /датами увольнения/)
  assert.match(html, /Увольняйте сотрудников с конкретной даты/)
  assert.doesNotMatch(html, /Telegram ID/)
  assert.doesNotMatch(html, /Telegram user ID/)
})

test('TasksPage renders dedicated task management screen with unassigned lane expectations', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(TasksPage),
    ),
  )

  assert.match(html, /Работы/)
  assert.match(html, /Создать задачу/)
  assert.match(html, /Задачи мастеров/)
  assert.match(html, /Фильтр по мастеру/)
  assert.match(html, /Без мастера/)
  assert.match(html, /снятием назначения/)
  assert.match(html, /Дата работ/)
  assert.match(html, /Ожидает назначения/)
})

test('CustomersPage renders history screen with unassigned master fallback expectations', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(CustomersPage),
    ),
  )

  assert.match(html, /Клиентская база и история обслуживания/)
  assert.match(html, /История работ/)
  assert.match(html, /Откройте историю клиента или автомобиля/)
})

test('ReportsPage renders report shell with dismissed and unassigned compatibility expectations', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(ReportsPage),
    ),
  )

  assert.match(html, /Отчёты по мастерам/)
  assert.match(html, /задачи без назначенного мастера/)
  assert.match(html, /история даже по уволенным мастерам/)
  assert.match(html, /Дата от/)
  assert.match(html, /Дата до/)
  assert.match(html, /Нет доступных мастеров/)
})

test('ActivityPage renders activity shell with dismissed and unassigned compatibility expectations', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      undefined,
      React.createElement(ActivityPage),
    ),
  )

  assert.match(html, /Журнал активности/)
  assert.match(html, /события без назначенного мастера/)
  assert.match(html, /записи по уволенным мастерам/)
})
