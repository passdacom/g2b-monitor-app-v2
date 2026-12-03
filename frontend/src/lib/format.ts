export const count = (n: number | null | undefined) => (n == null ? '—' : n.toLocaleString('ko-KR'))
export function formatKRW(n: number | null | undefined, full = false) {
  if (n == null || !Number.isFinite(n)) return '—'
  if (full || Math.abs(n) < 10000) return count(n) + '원'
  const unit = Math.abs(n) >= 100000000 ? 100000000 : 10000
  return (
    (n / unit).toLocaleString('ko-KR', { maximumFractionDigits: 2 }) +
    (unit === 10000 ? '만원' : '억원')
  )
}
export const formatRate = (n: number | null | undefined) => (n == null ? '—' : n.toFixed(2) + '%')
const pad = (n: number) => String(n).padStart(2, '0')
export function localDate(d = new Date()) {
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
}
export function dateRange(days: number, end = new Date()) {
  const first = new Date(end)
  first.setDate(first.getDate() - days + 1)
  return { start_date: days > 0 ? localDate(first) : '', end_date: days > 0 ? localDate(end) : '' }
}
export function formatDDay(day: string | null | undefined, now = new Date()) {
  if (!day) return '마감'
  const delta =
    (Date.parse(day.slice(0, 10) + 'T00:00:00Z') - Date.parse(localDate(now) + 'T00:00:00Z')) /
    86400000
  return !Number.isFinite(delta) || delta < 0 ? '마감' : delta === 0 ? 'D-Day' : 'D-' + delta
}
export function safeUrl(value: string | null | undefined) {
  try {
    const url = new URL((value ?? '').trim().replaceAll('^', '&'))
    return ['http:', 'https:'].includes(url.protocol) ? url.href : null
  } catch {
    return null
  }
}
export function timestamp(value: string | null | undefined) {
  if (!value) return '—'
  const d = new Date(/(?:Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + 'Z')
  return Number.isNaN(d.getTime())
    ? '—'
    : localDate(d) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes())
}
export const dateTime = (day?: string | null, time?: string | null) =>
  day ? [day, time?.slice(0, 5)].filter(Boolean).join(' ') : '—'
