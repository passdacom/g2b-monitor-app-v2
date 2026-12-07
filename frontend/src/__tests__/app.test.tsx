import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { expect, it, vi } from 'vitest'
import App from '../App'
import { ThemeProvider } from '../lib/theme'
import { ToastContainer } from '../components/common/ToastContainer'
import { localDate } from '../lib/format'

function start(role: 'admin' | 'user' | null) {
  const no = 'R26BK001',
    title = '공공기관 시설보험 가입',
    today = localDate()
  const user = role ? { id: 4, username: 'analyst', displayName: '조달팀', role } : null
  const bid = {
    id: 2,
    bidNtceNo: no,
    bidNtceNm: title,
    bidClseDate: today,
    presmptPrce: 125000000,
    bsnsDivNm: '용역',
    ntceInsttNm: '조달청',
    bidNtceUrl: 'https://example.org/bid',
  }
  const settings = {
    userId: 4,
    defaultBsnsDiv: '',
    defaultStatus: '',
    defaultSort: 'bid_clse_date',
    defaultUseKeywords: true,
    defaultDateRange: 0,
    theme: 'dark',
    telegramEnabled: false,
    telegramGroupId: null,
    telegramChatId: '',
  }
  const summary = {
    totalBids: 100,
    closingBids: 3,
    activeBids: 20,
    todayBids: 4,
    lastSyncAt: '2026-01-01T00:00:00Z',
  }
  const paths: Record<string, unknown> = {
    '/api/auth/me': { user },
    '/api/auth/settings': settings,
    '/api/bids/summary': summary,
    '/api/groups': [
      { id: 5, groupName: '전체', isActive: false, keywordCount: 0 },
      { id: 9, groupName: '보험', isActive: true, keywordCount: 0 },
    ],
    '/api/groups/9/keywords': { include: [], exclude: [] },
    '/api/favorites/list': { bidNtceNos: [] },
    '/api/bids': {
      items: [bid],
      total: 1,
      page: 1,
      pages: 1,
      per_page: 30,
      fetchedAt: new Date().toISOString(),
    },
    ['/api/bids/' + no]: { ...bid, isFavorite: false },
    ['/api/bids/' + no + '/similar']: {
      items: [],
      keywords: ['보험'],
      originalName: title,
      searchPattern: '보험',
    },
    '/api/successful-bids': {
      items: [
        { ...bid, prtcptCnum: 2, opengDate: today, sucsfbidAmt: 10000, sucsfbidCmpnyNm: '보험사' },
      ],
      total: 1,
      page: 1,
      pages: 1,
      per_page: 25,
    },
    ['/api/bids/' + no + '/participations']: [{ id: 1, cmpnyNm: '보험사', rank: 1, bidRate: 90 }],
    '/api/admin/jobs': [],
    '/api/admin/stats': {
      ...summary,
      totalUsers: 2,
      totalSuccessful: 10,
      totalParticipations: 20,
      todaySuccessful: 1,
    },
    '/api/admin/version': { version: '2.0.0' },
  }
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    expect(init?.credentials).toBe('include')
    const { pathname } = new URL(String(input), 'http://localhost')
    if (!(pathname in paths)) throw new Error('Unexpected request ' + pathname)
    return new Response(JSON.stringify(paths[pathname]), {
      headers: {
        'Content-Type': 'application/json',
        'X-Participation-Actual': '1',
        'X-Participation-Expected': '2',
        'X-Participation-Incomplete': 'true',
      },
    })
  })
  vi.stubGlobal('fetch', fetcher)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } })
  render(
    <QueryClientProvider client={client}>
      <ThemeProvider>
        <ToastContainer>
          <App />
        </ToastContainer>
      </ThemeProvider>
    </QueryClientProvider>,
  )
  return { fetcher, paths, title, no }
}
it('opens notice, comparison and keyword dialogs for a regular account', async () => {
  const { title, fetcher } = start('user')
  await screen.findByRole('button', { name: '조달팀' })
  expect(screen.getByRole('heading', { name: '조달 현황' })).toBeVisible()
  expect((await screen.findAllByText('D-Day')).length).toBeGreaterThan(0)
  expect(screen.queryByRole('button', { name: '관리자 콘솔' })).toBeNull()
  fireEvent.click((await screen.findAllByRole('button', { name: title }))[0])
  const detail = await screen.findByRole('dialog', { name: '공고 상세' })
  expect(await within(detail).findByRole('link', { name: '나라장터 원문' })).toHaveAttribute(
    'rel',
    'noopener noreferrer',
  )
  fireEvent.click(within(detail).getByRole('button', { name: '유사 공고' }))
  const similar = await screen.findByRole('dialog', { name: '유사 공고 비교' })
  expect(within(similar).getByRole('checkbox')).toBeChecked()
  await waitFor(() =>
    expect(fetcher.mock.calls.some(([url]) => String(url).includes('same_institution=true'))).toBe(
      true,
    ),
  )
  fireEvent.click(within(similar).getByRole('button', { name: '유사 공고 비교 닫기' }))
  fireEvent.click(within(detail).getByRole('button', { name: '공고 상세 닫기' }))
  fireEvent.click(screen.getByRole('button', { name: '키워드 관리' }))
  const drawer = await screen.findByRole('dialog', { name: '키워드 관리' })
  expect(await within(drawer).findByRole('heading', { name: '키워드 편집' })).toBeVisible()
})
it('loads the fallback keywords without refetching the deleted active group', async () => {
  const { fetcher, paths } = start('user')
  const fallback = { id: 5, groupName: '전체', isActive: true, keywordCount: 0 }
  paths['/api/groups/5/keywords'] = { include: [], exclude: [] }
  await screen.findByRole('button', { name: '조달팀' })
  fireEvent.click(screen.getByRole('button', { name: '키워드 관리' }))
  const drawer = within(await screen.findByRole('dialog', { name: '키워드 관리' }))
  await drawer.findByRole('heading', { name: '포함 키워드 0' })
  vi.stubGlobal('confirm', () => true)
  fetcher.mockClear().mockImplementationOnce(async (url, init) => {
    expect([url, init?.method]).toEqual(['/api/groups/9', 'DELETE'])
    paths['/api/groups'] = [fallback]
    delete paths['/api/groups/9/keywords']
    return new Response('{}')
  })
  fireEvent.click(drawer.getByRole('button', { name: '선택한 그룹 삭제' }))
  await drawer.findByRole('heading', { name: '전체' })
  await drawer.findByRole('heading', { name: '포함 키워드 0' })
  const requests = fetcher.mock.calls.map(([url]) => url)
  expect(requests).toContain('/api/groups/5/keywords')
  expect(requests).not.toContain('/api/groups/9/keywords')
})
it.each(['user', 'admin'] as const)(
  'gates admin navigation and participation refresh for %s',
  async (role) => {
    const { title } = start(role)
    await screen.findByRole('button', { name: '조달팀' })
    if (role === 'admin') {
      fireEvent.click(screen.getByRole('button', { name: '관리자 콘솔' }))
      expect(await screen.findByRole('heading', { name: '시스템 상태' })).toBeVisible()
    } else expect(screen.queryByRole('button', { name: '관리자 콘솔' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '낙찰정보' }))
    fireEvent.click((await screen.findAllByRole('button', { name: title }))[0])
    const modal = await screen.findByRole('dialog', { name: '개찰 결과 · 참여업체' })
    expect(await within(modal).findByText('일부 업체 미수집')).toBeVisible()
    expect(within(modal).getByText('실제 1 / 예상 2')).toBeVisible()
    expect(!!within(modal).queryByRole('button', { name: '참여업체 재수집' })).toBe(
      role === 'admin',
    )
  },
)
it('keeps public browsing available and prompts guests to log in for private tools', async () => {
  const { fetcher } = start(null)
  await screen.findByText('키워드 그룹과 즐겨찾기는 로그인 후 이용하세요')
  fireEvent.click(screen.getByRole('button', { name: '키워드 관리' }))
  expect(await screen.findByRole('dialog', { name: '로그인' })).toBeVisible()
  expect(fetcher.mock.calls.some(([url]) => String(url) === '/api/groups')).toBe(false)
})

it('sends the stored notice number when toggling a favorite and surfaces an API failure', async () => {
  const { fetcher, no } = start('user')
  await screen.findByRole('button', { name: '조달팀' })
  const buttons = await screen.findAllByRole('button', { name: no + ' 즐겨찾기 추가' })
  await waitFor(() =>
    expect(fetcher.mock.calls.some(([url]) => url === '/api/favorites/list')).toBe(true),
  )
  fetcher.mockImplementationOnce(async (input, init) => {
    expect(input).toBe('/api/favorites/toggle')
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({ bid_ntce_no: no })
    return new Response(JSON.stringify({ detail: '즐겨찾기 저장 실패' }), { status: 403 })
  })
  fireEvent.click(buttons[0])
  expect(await screen.findByRole('alert')).toHaveTextContent('즐겨찾기 저장 실패')
})

it('sends endpoint-specific query parameters when switching between lists', async () => {
  const { fetcher } = start('user')
  await screen.findByRole('button', { name: '조달팀' })
  fireEvent.click(screen.getByRole('button', { name: '공사' }))
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: '시설 보험' } })
  fireEvent.click(screen.getByRole('button', { name: '검색' }))
  await waitFor(() =>
    expect(
      fetcher.mock.calls.some(([url]) => {
        const u = new URL(String(url), 'http://local')
        return (
          u.pathname === '/api/bids' &&
          u.searchParams.get('bsns_div') === '공사' &&
          u.searchParams.get('search') === '시설 보험' &&
          u.searchParams.get('per_page') === '30'
        )
      }),
    ).toBe(true),
  )
  fireEvent.click(screen.getByRole('button', { name: '낙찰정보' }))
  await waitFor(() =>
    expect(
      fetcher.mock.calls.some(([url]) => {
        const u = new URL(String(url), 'http://local')
        return (
          u.pathname === '/api/successful-bids' &&
          u.searchParams.get('per_page') === '25' &&
          !u.searchParams.has('bsns_div') &&
          u.searchParams.get('search') === '시설 보험'
        )
      }),
    ).toBe(true),
  )
})

it('keeps applied filters when the compact filter controls are collapsed', async () => {
  start(null)
  await screen.findByText('키워드 그룹과 즐겨찾기는 로그인 후 이용하세요')
  const toggle = screen.getByRole('button', { name: '조회 조건' })
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  fireEvent.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'true')
  const options = document.getElementById(toggle.getAttribute('aria-controls')!)!
  const division = within(options).getByRole('button', { name: '공사' })
  fireEvent.click(division)
  fireEvent.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(toggle).toHaveAccessibleName('조회 조건 적용 1')
  fireEvent.click(toggle)
  expect(division).toHaveAttribute('aria-pressed', 'true')
})

it('opens the bid detail drawer directly from the ?bid= query parameter and clears it on close', async () => {
  window.history.replaceState(null, '', '/?bid=R26BK001')
  try {
    start(null)
    const detail = await screen.findByRole('dialog', { name: '공고 상세' })
    expect(await within(detail).findByRole('heading', { name: '공공기관 시설보험 가입' })).toBeVisible()
    fireEvent.click(within(detail).getByRole('button', { name: '공고 상세 닫기' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: '공고 상세' })).toBeNull())
    expect(window.location.search).toBe('')
  } finally {
    window.history.replaceState(null, '', '/')
  }
})
