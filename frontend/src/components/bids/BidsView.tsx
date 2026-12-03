import { RefreshCw } from 'lucide-react'
import type { Bid, User } from '../../lib/types'
import { useBidList, type Filters } from '../../hooks/useBids'
import { count, formatKRW, timestamp } from '../../lib/format'
import { EmptyState, QueryState } from '../common/EmptyState'
import { StatusBadge } from '../common/StatusBadge'
import { BookmarkButton, Pagination } from './ListParts'
export interface BidActions {
  open: (no: string) => void
  toggle: (no: string) => void
  saved: string[]
  busy: boolean
}
function BidName({
  bid,
  open,
}: {
  bid: Partial<Bid> & { bidNtceNo: string }
  open: (no: string) => void
}) {
  return (
    <>
      <button className="title-link" onClick={() => open(bid.bidNtceNo)}>
        {bid.bidNtceNm || bid.bidNtceNo}
      </button>
      <span className="sub num">{bid.bidNtceNo}</span>
    </>
  )
}
export function BidRows({
  rows,
  open,
  toggle,
  saved,
  busy,
}: { rows: (Partial<Bid> & { bidNtceNo: string })[] } & BidActions) {
  const bookmark = (no: string) => (
    <BookmarkButton no={no} selected={saved.includes(no)} toggle={toggle} disabled={busy} />
  )
  return (
    <>
      <div className="desktop table-scroll">
        <table className="ledger">
          <colgroup>
            {['6%', '6%', '31%', '14%', '14%', '11%', '11%', '7%'].map((w, i) => (
              <col key={i} style={{ width: w }} />
            ))}
          </colgroup>
          <thead>
            <tr>
              <th scope="col">관심</th>
              <th scope="col">업무</th>
              <th scope="col">공고명 / 공고번호</th>
              <th scope="col">공고기관</th>
              <th scope="col" className="money">추정가격</th>
              <th scope="col">공고일</th>
              <th scope="col">마감일</th>
              <th scope="col">기한</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((b) => (
              <tr key={b.bidNtceNo}>
                <td>{bookmark(b.bidNtceNo)}</td>
                <td>
                  <span className="tag">{b.bsnsDivNm || '—'}</span>
                </td>
                <td>
                  <BidName bid={b} open={open} />
                </td>
                <td>{b.ntceInsttNm || '—'}</td>
                <td className="num money" title={formatKRW(b.presmptPrce, true)}>
                  {formatKRW(b.presmptPrce)}
                </td>
                <td className="num date">{b.bidNtceDate || '—'}</td>
                <td className="num date">
                  {b.bidClseDate || '—'}
                  <span className="sub">{b.bidClseTm || ''}</span>
                </td>
                <td>
                  <StatusBadge date={b.bidClseDate} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mobile records">
        {rows.map((b) => (
          <li key={b.bidNtceNo}>
            <div className="card-line">
              <span className="tag">{b.bsnsDivNm || '—'}</span>
              <StatusBadge date={b.bidClseDate} />
              {bookmark(b.bidNtceNo)}
            </div>
            <BidName bid={b} open={open} />
            <p>{b.ntceInsttNm || '—'}</p>
            <div className="card-foot">
              <span>
                추정가격 <b className="num">{formatKRW(b.presmptPrce)}</b>
              </span>
              <span>
                마감 <b className="num">{b.bidClseDate || '—'}</b>
              </span>
            </div>
          </li>
        ))}
      </ul>
    </>
  )
}
export function BidsView({
  f,
  page,
  setPage,
  user,
  ...actions
}: { f: Filters; page: number; setPage: (p: number) => void; user: User | null } & BidActions) {
  const q = useBidList(f, page, user),
    data = q.data
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>
          입찰공고 <span className="count num">{count(data?.total)}</span>
        </h2>
        <button className="quiet" onClick={() => q.refetch()} disabled={q.isFetching}>
          <RefreshCw />
          <span>새로고침</span>
        </button>
      </div>
      <QueryState query={q} />
      {data && (
        <>
          {data.items.length ? (
            <BidRows rows={data.items} {...actions} />
          ) : (
            <EmptyState description="검색어나 조회 기간을 변경해 보세요" />
          )}
          <Pagination page={page} total={data.total} size={30} set={setPage} />
          <div className="fetched">
            최근 조회 <time className="num">{timestamp(data.fetchedAt)}</time>
          </div>
        </>
      )}
    </section>
  )
}
