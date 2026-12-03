import type { Participant } from './types'

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}
export function params(values: Record<string, string | number | boolean | null | undefined>) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
  }
  return search.toString() ? '?' + search.toString() : ''
}
export const bidPath = (no: string) => '/bids/' + encodeURIComponent(no)
async function request(path: string, method: string, body?: unknown, signal?: AbortSignal) {
  const response = await fetch('/api' + path, {
    method,
    credentials: 'include',
    signal,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const detail = Array.isArray(data?.detail)
      ? data.detail
          .map((e: { msg?: string }) => e.msg)
          .filter(Boolean)
          .join(' · ')
      : data?.detail
    const fallback =
      response.status === 401
        ? '로그인이 필요합니다'
        : response.status === 403
          ? '접근 권한이 없습니다'
          : '요청을 처리하지 못했습니다'
    throw new ApiError(response.status, typeof detail === 'string' && detail ? detail : fallback)
  }
  return response
}
export async function api<T>(
  path: string,
  method = 'GET',
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await request(path, method, body, signal)
  return response.json()
}
export async function participation(no: string, signal?: AbortSignal) {
  const res = await request(bidPath(no) + '/participations', 'GET', undefined, signal)
  const rows: Participant[] = await res.json()
  const expected = res.headers.get('X-Participation-Expected')
  return {
    rows,
    actual: Number(res.headers.get('X-Participation-Actual') || rows.length),
    expected: expected ? Number(expected) : null,
    incomplete: res.headers.get('X-Participation-Incomplete') === 'true',
  }
}
