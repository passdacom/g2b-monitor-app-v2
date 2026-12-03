import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, bidPath, params } from '../../lib/api'
import { formatKRW } from '../../lib/format'
import type { Bid } from '../../lib/types'
import { Overlay } from '../common/Overlay'
import { EmptyState, QueryState } from '../common/EmptyState'
export function SimilarBidsModal({
  no,
  close,
  open,
}: {
  no: string
  close: () => void
  open: (no: string) => void
}) {
  const [same, set] = useState(true)
  const q = useQuery({
    queryKey: ['similar', no, same],
    queryFn: ({ signal }) =>
      api<{ items: Bid[]; originalName: string; searchPattern: string; keywords: string[] }>(
        bidPath(no) + '/similar' + params({ same_institution: same }),
        'GET',
        undefined,
        signal,
      ),
  })
  return (
    <Overlay title="유사 공고 비교" wide close={close}>
      <p className="num muted">{no}</p>
      <h3>{q.data?.originalName}</h3>
      <label className="check">
        <input type="checkbox" checked={same} onChange={(e) => set(e.target.checked)} />
        동일 기관만 보기
      </label>
      <QueryState query={q} />
      {q.data && (
        <>
          <div className="chips">
            {q.data.keywords.map((k) => (
              <span className="tag" key={k}>
                {k}
              </span>
            ))}
          </div>
          {q.data.items.length ? (
            <>
              <div className="table-scroll desktop">
                <table>
                  <thead>
                    <tr>
                      <th>공고명</th>
                      <th>공고기관</th>
                      <th>공고일</th>
                      <th className="money">추정가격</th>
                    </tr>
                  </thead>
                  <tbody>
                    {q.data.items.map((b) => (
                      <tr key={b.id}>
                        <td>
                          <button className="title-link" onClick={() => open(b.bidNtceNo)}>
                            {b.bidNtceNm || b.bidNtceNo}
                          </button>
                        </td>
                        <td>{b.ntceInsttNm}</td>
                        <td className="num">{b.bidNtceDate}</td>
                        <td className="num money">{formatKRW(b.presmptPrce)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="mobile records">
                {q.data.items.map((b) => (
                  <li key={b.id}>
                    <button className="title-link" onClick={() => open(b.bidNtceNo)}>
                      {b.bidNtceNm || b.bidNtceNo}
                    </button>
                    <p>{b.ntceInsttNm}</p>
                    <div className="card-foot num">
                      {b.bidNtceDate}
                      <b>{formatKRW(b.presmptPrce)}</b>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <EmptyState title="일치하는 과거 공고가 없습니다" />
          )}
        </>
      )}
    </Overlay>
  )
}
