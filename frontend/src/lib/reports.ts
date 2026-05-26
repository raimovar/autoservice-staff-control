import type { HistoryTask } from './customer-history'
import { getMasterStatusMeta, type Master } from './dashboard'

export type MasterReportPeriod = {
  date_from: string
  date_to: string
}

export type MasterReportSummary = {
  total: number
  planned: number
  in_progress: number
  completed: number
}

export type MasterReport = {
  master: Master
  period: MasterReportPeriod
  summary: MasterReportSummary
  tasks: HistoryTask[]
}

export function validateReportDateRange(dateFrom: string, dateTo: string): void {
  if (dateFrom && dateTo && dateFrom > dateTo) {
    throw new Error('Дата «от» не может быть позже даты «до».')
  }
}

export function getLocalTodayDate(now: Date = new Date(), timezoneOffsetMinutes: number = now.getTimezoneOffset()): string {
  const offsetMs = timezoneOffsetMinutes * 60_000
  return new Date(now.getTime() - offsetMs).toISOString().slice(0, 10)
}

export function formatReportMasterOptionLabel(master: Master): string {
  const statusMeta = getMasterStatusMeta(master)
  return `${master.full_name}${master.is_active ? '' : ` (${statusMeta.label})`}`
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isNullableString(value: unknown): value is string | null | undefined {
  return value === null || value === undefined || typeof value === 'string'
}

function parseMaster(value: unknown): Master | null {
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

function parseHistoryTask(value: unknown): HistoryTask | null {
  if (!isRecord(value)) return null
  const master = value.master === null ? null : parseMaster(value.master)
  if (
    typeof value.id !== 'string'
    || !isNullableString(value.master_id)
    || typeof value.title !== 'string'
    || typeof value.description !== 'string'
    || !['planned', 'in_progress', 'completed'].includes(String(value.status))
    || typeof value.work_date !== 'string'
    || !isNullableString(value.client_name)
    || !isNullableString(value.vehicle_plate)
    || !isNullableString(value.client_phone)
    || (value.master !== null && value.master !== undefined && master === null)
  ) {
    return null
  }

  return {
    id: value.id,
    master_id: value.master_id ?? null,
    title: value.title,
    description: value.description,
    status: value.status as HistoryTask['status'],
    work_date: value.work_date,
    client_name: value.client_name ?? null,
    vehicle_plate: value.vehicle_plate ?? null,
    client_phone: value.client_phone ?? null,
    master,
  }
}

export function parseMasterReport(payload: unknown): MasterReport {
  if (!isRecord(payload) || !Array.isArray(payload.tasks) || !isRecord(payload.period) || !isRecord(payload.summary)) {
    throw new Error('Сервер вернул некорректный отчёт по мастеру.')
  }

  const master = parseMaster(payload.master)
  const tasks = payload.tasks.map(parseHistoryTask)
  const period = payload.period
  const summary = payload.summary

  if (
    master === null
    || tasks.some((task) => task === null)
    || typeof period.date_from !== 'string'
    || typeof period.date_to !== 'string'
    || typeof summary.total !== 'number'
    || typeof summary.planned !== 'number'
    || typeof summary.in_progress !== 'number'
    || typeof summary.completed !== 'number'
  ) {
    throw new Error('Сервер вернул некорректный отчёт по мастеру.')
  }

  return {
    master,
    period: {
      date_from: period.date_from,
      date_to: period.date_to,
    },
    summary: {
      total: summary.total,
      planned: summary.planned,
      in_progress: summary.in_progress,
      completed: summary.completed,
    },
    tasks: tasks as HistoryTask[],
  }
}
