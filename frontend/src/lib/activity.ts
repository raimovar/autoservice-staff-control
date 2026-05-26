import type { Master } from './dashboard'

export type ActivityEvent = {
  id: string
  event_type: string
  source: string
  created_at: string
  description: string
  master: Master | null
  task_id: string | null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isNullableString(value: unknown): value is string | null | undefined {
  return value === null || value === undefined || typeof value === 'string'
}

function parseMaster(value: unknown): Master | null {
  if (value === null || value === undefined) return null
  if (!isRecord(value)) return null
  if (
    typeof value.id !== 'string'
    || typeof value.full_name !== 'string'
    || !isNullableString(value.telegram_user_id)
    || typeof value.is_active !== 'boolean'
    || !isNullableString(value.dismissal_date)
  ) {
    return null
  }

  return {
    id: value.id,
    full_name: value.full_name,
    telegram_user_id: value.telegram_user_id ?? null,
    is_active: value.is_active,
    dismissal_date: value.dismissal_date ?? null,
  }
}

function parseActivityEvent(value: unknown): ActivityEvent | null {
  if (!isRecord(value)) return null
  const master = parseMaster(value.master)
  if (
    typeof value.id !== 'string'
    || typeof value.event_type !== 'string'
    || typeof value.source !== 'string'
    || typeof value.created_at !== 'string'
    || typeof value.description !== 'string'
    || !isNullableString(value.task_id)
    || (value.master !== null && value.master !== undefined && master === null)
  ) {
    return null
  }

  return {
    id: value.id,
    event_type: value.event_type,
    source: value.source,
    created_at: value.created_at,
    description: value.description,
    master,
    task_id: value.task_id ?? null,
  }
}

export function parseActivityEvents(payload: unknown): ActivityEvent[] {
  if (!Array.isArray(payload)) {
    throw new Error('Сервер вернул некорректный журнал активности.')
  }

  const events = payload.map(parseActivityEvent)
  if (events.some((event) => event === null)) {
    throw new Error('Сервер вернул некорректный журнал активности.')
  }

  return events as ActivityEvent[]
}
