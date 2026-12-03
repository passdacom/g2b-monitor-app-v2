import { describe, expect, it } from 'vitest'
import { formatDDay, formatKRW, formatRate, localDate, dateRange, safeUrl } from '../lib/format'
describe('조달 표시 형식', () => {
  it('displays Korean amounts, including the exact won value', () => {
    expect(formatKRW(125000000)).toBe('1.25억원')
    expect(formatKRW(230000)).toBe('23만원')
    expect(formatKRW(125000000, true)).toBe('125,000,000원')
    expect(formatKRW(0)).toBe('0원')
    expect(formatKRW(null)).toBe('—')
    expect(formatRate(91.1)).toBe('91.10%')
  })
  it('counts calendar days using the local date across a year boundary', () => {
    const now = new Date(2026, 0, 1, 0, 1)
    expect(localDate(now)).toBe('2026-01-01')
    expect(formatDDay('2026-01-01', now)).toBe('D-Day')
    expect(formatDDay('2026-01-02', now)).toBe('D-1')
    expect(formatDDay('2025-12-31', now)).toBe('마감')
    expect(formatDDay(null, now)).toBe('마감')
    expect(dateRange(7, now)).toEqual({ start_date: '2025-12-26', end_date: '2026-01-01' })
  })
  it('allows absolute HTTP(S) links only', () => {
    expect(safeUrl(' https://example.org/bid?a=1^b=2 ')).toBe('https://example.org/bid?a=1&b=2')
    expect(safeUrl('http://example.org')).toBe('http://example.org/')
    for (const unsafe of [
      'javascript:alert(1)',
      'data:text/html,test',
      '//example.org',
      '/local',
      null,
    ])
      expect(safeUrl(unsafe)).toBeNull()
  })
})
