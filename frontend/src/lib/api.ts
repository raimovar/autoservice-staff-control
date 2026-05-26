import { clearSession, getToken } from './auth'

const DEFAULT_API_BASE_URL = 'http://2.26.86.28:18000'
const API_BASE_URL = (import.meta as ImportMeta & { env?: Record<string, string | undefined> }).env?.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL

export class AuthRequiredError extends Error {
  constructor() {
    super('AUTH_REQUIRED')
    this.name = 'AuthRequiredError'
  }
}

export class ApiRequestError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
  }
}

type RequestOptions = RequestInit & {
  withAuth?: boolean
}

function isUserSafeMessage(message: string): boolean {
  return /^[\p{L}\p{N}\s.,:;!?()«»\-_/]+$/u.test(message) && message.length <= 200
}

async function readResponsePayload(response: Response): Promise<unknown> {
  const contentType = response.headers.get('content-type') ?? ''

  if (contentType.includes('application/json')) {
    return response.json().catch(() => null)
  }

  const text = await response.text().catch(() => '')
  return text.trim() || null
}

function normalizeErrorMessage(payload: unknown, status: number): string {
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const detail = payload.detail
    if (typeof detail === 'string' && isUserSafeMessage(detail)) {
      return detail
    }
  }

  if (typeof payload === 'string' && isUserSafeMessage(payload)) {
    return payload
  }

  if (status >= 500) {
    return 'На сервере произошла ошибка. Повторите попытку позже.'
  }

  return 'Не удалось обработать запрос. Повторите попытку.'
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers = new Headers(options.headers ?? {})
  headers.set('Content-Type', 'application/json')

  if (options.withAuth !== false) {
    const token = getToken()
    if (token) headers.set('Authorization', `Bearer ${token}`)
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    })
  } catch {
    throw new ApiRequestError('Не удалось соединиться с сервером. Обновите страницу и повторите попытку.', 0)
  }

  if (response.status === 401) {
    clearSession()
    throw new AuthRequiredError()
  }

  if (!response.ok) {
    const payload = await readResponsePayload(response)
    throw new ApiRequestError(normalizeErrorMessage(payload, response.status), response.status)
  }

  if (response.status === 204) {
    return undefined as T
  }

  const payload = await readResponsePayload(response)
  if (payload === null) {
    throw new ApiRequestError('Сервер вернул пустой ответ. Повторите попытку.', response.status)
  }

  if (typeof payload === 'string') {
    throw new ApiRequestError('Сервер вернул некорректный ответ. Повторите попытку.', response.status)
  }

  return payload as T
}
