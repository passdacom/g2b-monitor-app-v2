import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, params } from '../lib/api'
import type { User, Settings, Summary, Award, Page, BidsPage } from '../lib/types'
import { dateRange } from '../lib/format'
export type Filters = {
  search: string
  bsns_div: string
  status: string
  sort: string
  start_date: string
  end_date: string
  use_keywords: boolean
}
export function defaults(s?: Settings): Filters {
  return {
    search: '',
    bsns_div: s?.defaultBsnsDiv || '',
    status: s?.defaultStatus || '',
    sort: s?.defaultSort || 'bid_clse_date',
    use_keywords: s?.defaultUseKeywords ?? true,
    ...dateRange(s?.defaultDateRange ?? 0),
  }
}
export function useSummary() {
  return useQuery({
    queryKey: ['summary'],
    queryFn: ({ signal }) => api<Summary>('/bids/summary', 'GET', undefined, signal),
    refetchInterval: 60000,
  })
}
export function useBidList(f: Filters, p: number, user: User | null) {
  const query = params({ ...f, page: p, per_page: 30, use_keywords: !!user && f.use_keywords })
  return useQuery({
    queryKey: ['bids', user?.id, query],
    queryFn: ({ signal }) => api<BidsPage>('/bids' + query, 'GET', undefined, signal),
  })
}
export function useAwards(f: Filters, p: number, user: User | null) {
  const query = params({
    page: p,
    per_page: 25,
    search: f.search,
    start_date: f.start_date,
    end_date: f.end_date,
    use_keywords: !!user && f.use_keywords,
  })
  return useQuery({
    queryKey: ['successful-bids', user?.id, query],
    queryFn: ({ signal }) => api<Page<Award>>('/successful-bids' + query, 'GET', undefined, signal),
  })
}
export function useInvalidateKeywords() {
  const cache = useQueryClient()
  return () =>
    Promise.all(
      ['groups', 'keywords', 'bids', 'successful-bids'].map((key) =>
        cache.invalidateQueries({ queryKey: [key] }),
      ),
    )
}
