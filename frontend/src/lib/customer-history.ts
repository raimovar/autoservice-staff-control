import type { Master, TaskStatus } from './dashboard'

export type Vehicle = {
  id: string
  customer_id: string
  plate_number: string
  brand: string | null
  model: string | null
  year: number | null
}

export type Customer = {
  id: string
  full_name: string
  phone: string
  notes: string | null
  vehicles: Vehicle[]
}

export type HistoryTask = {
  id: string
  master_id: string | null
  title: string
  description: string
  status: TaskStatus
  work_date: string
  client_name?: string | null
  vehicle_plate?: string | null
  client_phone?: string | null
  master: Master | null
}

export type CustomerHistory = {
  customer: Customer
  completed_tasks: HistoryTask[]
}

export type VehicleHistory = {
  vehicle: Vehicle
  customer: Customer | null
  completed_tasks: HistoryTask[]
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

function parseVehicle(value: unknown): Vehicle | null {
  if (!isRecord(value)) return null
  if (
    typeof value.id !== 'string'
    || typeof value.customer_id !== 'string'
    || typeof value.plate_number !== 'string'
    || !isNullableString(value.brand)
    || !isNullableString(value.model)
    || !(value.year === null || value.year === undefined || typeof value.year === 'number')
  ) {
    return null
  }

  return {
    id: value.id,
    customer_id: value.customer_id,
    plate_number: value.plate_number,
    brand: value.brand ?? null,
    model: value.model ?? null,
    year: typeof value.year === 'number' ? value.year : null,
  }
}

function parseCustomer(value: unknown): Customer | null {
  if (!isRecord(value) || !Array.isArray(value.vehicles)) return null
  if (
    typeof value.id !== 'string'
    || typeof value.full_name !== 'string'
    || typeof value.phone !== 'string'
    || !isNullableString(value.notes)
  ) {
    return null
  }

  const vehicles = value.vehicles.map(parseVehicle)
  if (vehicles.some((vehicle) => vehicle === null)) return null

  return {
    id: value.id,
    full_name: value.full_name,
    phone: value.phone,
    notes: value.notes ?? null,
    vehicles: vehicles as Vehicle[],
  }
}

function parseHistoryTask(value: unknown): HistoryTask | null {
  if (!isRecord(value)) return null
  const master = parseMaster(value.master)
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
    status: value.status as TaskStatus,
    work_date: value.work_date,
    client_name: value.client_name ?? null,
    vehicle_plate: value.vehicle_plate ?? null,
    client_phone: value.client_phone ?? null,
    master,
  }
}

export function parseCustomerSearchResults(payload: unknown): Customer[] {
  if (!Array.isArray(payload)) {
    throw new Error('Сервер вернул некорректный список клиентов.')
  }

  const customers = payload.map(parseCustomer)
  if (customers.some((customer) => customer === null)) {
    throw new Error('Сервер вернул некорректный список клиентов.')
  }

  return customers as Customer[]
}

export function parseCustomerHistory(payload: unknown): CustomerHistory {
  if (!isRecord(payload) || !Array.isArray(payload.completed_tasks)) {
    throw new Error('Сервер вернул некорректную историю клиента.')
  }

  const customer = parseCustomer(payload.customer)
  const completedTasks = payload.completed_tasks.map(parseHistoryTask)
  if (customer === null || completedTasks.some((task) => task === null)) {
    throw new Error('Сервер вернул некорректную историю клиента.')
  }

  return {
    customer,
    completed_tasks: completedTasks as HistoryTask[],
  }
}

export function parseVehicleHistory(payload: unknown): VehicleHistory {
  if (!isRecord(payload) || !Array.isArray(payload.completed_tasks)) {
    throw new Error('Сервер вернул некорректную историю автомобиля.')
  }

  const vehicle = parseVehicle(payload.vehicle)
  const customer = payload.customer === null ? null : parseCustomer(payload.customer)
  const completedTasks = payload.completed_tasks.map(parseHistoryTask)
  if (vehicle === null || (customer === null && payload.customer !== null) || completedTasks.some((task) => task === null)) {
    throw new Error('Сервер вернул некорректную историю автомобиля.')
  }

  return {
    vehicle,
    customer,
    completed_tasks: completedTasks as HistoryTask[],
  }
}
