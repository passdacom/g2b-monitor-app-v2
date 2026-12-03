import { useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api'
import type { User, Watchlist } from '../../lib/types'
import { count } from '../../lib/format'
import { EmptyState, QueryState } from '../common/EmptyState'
import { BidRows, type BidActions } from './BidsView'
export function FavoritesView({ user, ...actions }: { user: User } & BidActions) {
  const q = useQuery({
    queryKey: ['favorites', user.id],
    queryFn: ({ signal }) => api<Watchlist>('/favorites', 'GET', undefined, signal),
  })
  const rows = q.data?.favorites.map((f) => ({ ...f.bidInfo, bidNtceNo: f.bidNtceNo }))
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>
          즐겨찾기 <span className="count num">{count(rows?.length)}</span>
        </h2>
      </div>
      <QueryState query={q} />
      {rows &&
        (rows.length ? (
          <BidRows rows={rows} {...actions} saved={q.data!.bidNtceNos} />
        ) : (
          <EmptyState
            title="저장한 공고가 없습니다"
            description="입찰공고의 북마크를 누르면 여기에 모입니다"
          />
        ))}
    </section>
  )
}
