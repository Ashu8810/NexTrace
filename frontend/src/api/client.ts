import type { CompanyDetail, CompanyList, HealthResponse } from './types'

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000/api'
).replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number | null

  constructor(message: string, status: number | null = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    if (typeof body.detail === 'string') return body.detail
    if (Array.isArray(body.detail)) {
      const messages = body.detail.flatMap((item: unknown) =>
        item &&
        typeof item === 'object' &&
        'msg' in item &&
        typeof item.msg === 'string'
          ? [item.msg]
          : [],
      )
      if (messages.length) return messages.join('. ')
    }
  }
  return status === 503
    ? 'The database is currently unavailable. Please try again.'
    : `Request failed (HTTP ${status}).`
}

export async function apiRequest<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {
  const timeout = AbortSignal.timeout(15_000)
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: { Accept: 'application/json' },
    })
    const raw = await response.text()
    let body: unknown = null
    try {
      body = JSON.parse(raw, (_key: string, value: unknown) => {
        if (typeof value === 'number' && Number.isInteger(value) && !Number.isSafeInteger(value)) {
          throw new ApiError('The API returned an integer outside JavaScript’s safe range. This record cannot be displayed without losing precision.')
        }
        return value
      })
    } catch (error) {
      if (error instanceof ApiError) throw error
    }
    if (!response.ok)
      throw new ApiError(errorMessage(body, response.status), response.status)
    if (body === null)
      throw new ApiError(
        'The API returned an unreadable response.',
        response.status,
      )
    return body as T
  } catch (error) {
    if (signal?.aborted || error instanceof ApiError) throw error
    if (timeout.aborted)
      throw new ApiError('The API took too long to respond. Please try again.')
    throw new ApiError(
      'Unable to reach NexTrace. Check that the API is running and allows this workspace origin.',
    )
  }
}

export function getCompanies(
  options: { q?: string; page?: number; pageSize?: number } = {},
  signal?: AbortSignal,
) {
  const params = new URLSearchParams({
    page: String(options.page ?? 1),
    page_size: String(options.pageSize ?? 20),
  })
  if (options.q?.trim()) params.set('q', options.q.trim())
  return apiRequest<CompanyList>(`/companies?${params}`, signal)
}

export function getCompany(id: string, signal?: AbortSignal) {
  return apiRequest<CompanyDetail>(
    `/companies/${encodeURIComponent(id)}`,
    signal,
  )
}

export function getHealth(signal?: AbortSignal) {
  return apiRequest<HealthResponse>('/health', signal)
}
