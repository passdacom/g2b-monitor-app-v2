import { ChevronRight } from 'lucide-react'
import type { Award, User } from '../../lib/types'
import { count, formatKRW, formatRate } from '../../lib/format'
import { type Filters, useAwards } from '../../hooks/useBids'
import { EmptyState, QueryState } from '../common/EmptyState'
import { Pagination } from './ListParts'
export function SuccessfulBidsView({
  f,
  page,
  setPage,
  user,
  open,
}: {
  f: Filters
  page: number
  setPage: (p: number) => void
  user: User | null
  open: (b: Award) => void
}) {
  const q = useAwards(f, page, user),
    data = q.data
  const summary = [
    f.search && '검색어 ' + f.search,
    (f.start_date || f.end_date) && [f.start_date || '처음', f.end_date || '현재'].join(' – '),
    user && f.use_keywords && '키워드 적용',
  ]
    .filter(Boolean)
    .join(' · ')
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>
          낙찰정보 <span className="count num">{count(data?.total)}</span>
        </h2>
        {summary && <span className="muted">{summary}</span>}
      </div>
      <QueryState query={q} />
      {data && (
        <>
          {data.items.length === 0 ? (
            <EmptyState />
          ) : (
            <>
              <div className="desktop table-scroll">
                <table className="ledger">
                  <colgroup>
                    {[31, 16, 16, 12, 8, 10, 7].map((w, i) => (
                      <col key={i} style={{ width: w + '%' }} />
                    ))}
                  </colgroup>
                  <thead>
                    <tr>
                      <th scope="col">공고명 / 공고번호</th>
                      <th scope="col">공고기관</th>
                      <th scope="col">낙찰업체</th>
                      <th scope="col" className="money">낙찰금액</th>
                      <th scope="col" className="money">낙찰률</th>
                      <th scope="col">개찰일</th>
                      <th scope="col">상세</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((b) => (
                      <tr key={b.bidNtceNo}>
                        <td>
                          <button className="title-link" onClick={() => open(b)}>
                            {b.bidNtceNm || b.bidNtceNo}
                          </button>
                          <span className="sub num">{b.bidNtceNo}</span>
                        </td>
                        <td>{b.ntceInsttNm}</td>
                        <td>{b.failReason || b.sucsfbidCmpnyNm || '—'}</td>
                        <td className="num money" title={formatKRW(b.sucsfbidAmt, true)}>
                          {formatKRW(b.sucsfbidAmt)}
                        </td>
                        <td className="num money">{formatRate(b.sucsfbidRate)}</td>
                        <td className="num">{b.opengDate}</td>
                        <td>
                          <button
                            className="icon-btn"
                            aria-label={b.bidNtceNo + ' 참여업체'}
                            onClick={() => open(b)}
                          >
                            <ChevronRight />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="mobile records">
                {data.items.map((b) => (
                  <li key={b.bidNtceNo}>
                    <span className="tag">{b.failReason ? '유찰' : '개찰'}</span>
                    <button className="title-link" onClick={() => open(b)}>
                      {b.bidNtceNm || b.bidNtceNo}
                    </button>
                    <span className="sub num">{b.bidNtceNo}</span>
                    <p>
                      {b.ntceInsttNm} · {b.sucsfbidCmpnyNm || b.failReason || '—'}
                    </p>
                    <div className="card-foot num">
                      <b>{formatKRW(b.sucsfbidAmt)}</b>
                      <span>
                        {formatRate(b.sucsfbidRate)} · {b.opengDate}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
          <Pagination total={data.total} size={25} page={page} set={setPage} />
        </>
      )}
    </section>
  )
}
