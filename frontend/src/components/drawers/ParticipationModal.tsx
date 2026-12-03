import { useQuery } from '@tanstack/react-query'
import { CheckCircle2, RefreshCw, TriangleAlert } from 'lucide-react'
import { api, bidPath, participation } from '../../lib/api'
import { count, dateTime, formatKRW, formatRate } from '../../lib/format'
import type { Award } from '../../lib/types'
import { Overlay } from '../common/Overlay'
import { EmptyState, QueryState } from '../common/EmptyState'
import { useAction } from '../common/ToastContainer'
import { ExternalBidLink } from './BidDetailDrawer'
export function ParticipationModal({
  bid: b,
  admin,
  close,
}: {
  bid: Award
  admin: boolean
  close: () => void
}) {
  const a = useAction()
  const q = useQuery({
      queryKey: ['participants', b.bidNtceNo],
      queryFn: ({ signal }) => participation(b.bidNtceNo, signal),
    }),
    data = q.data
  return (
    <Overlay title="개찰 결과 · 참여업체" wide close={close}>
      <header className="detail-title">
        <span className="sub num">
          {b.bidNtceNo} / {b.bidNtceOrd || '—'}
        </span>
        <h3>{b.bidNtceNm}</h3>
        <p>
          {b.ntceInsttNm} · <span className="num">{dateTime(b.opengDate, b.opengTm)}</span>
        </p>
      </header>
      <dl className="facts">
        <div>
          <dt>{b.failReason ? '유찰 사유' : '낙찰업체'}</dt>
          <dd>{b.failReason || b.sucsfbidCmpnyNm || '—'}</dd>
        </div>
        <div>
          <dt>낙찰금액 / 낙찰률</dt>
          <dd className="num">
            {formatKRW(b.sucsfbidAmt, true)} / {formatRate(b.sucsfbidRate)}
          </dd>
        </div>
      </dl>
      <div className="tools action-row">
        <ExternalBidLink value={b.bidNtceUrl} />
        {admin && (
          <button
            disabled={a.pending}
            onClick={() =>
              a.run(async () => {
                const r = await api<{ count: number }>(
                  bidPath(b.bidNtceNo) + '/participations/fetch',
                  'POST',
                )
                await q.refetch()
                a.notify(count(r.count) + '개 참여업체를 새로 수집했습니다')
              })
            }
          >
            <RefreshCw />
            {a.pending ? '수집 중…' : '참여업체 재수집'}
          </button>
        )}
      </div>
      <QueryState query={q} />
      {data && (
        <>
          <div
            className={
              'notice ' +
              (data.incomplete ? 'warning' : data.expected === null ? 'neutral' : 'success')
            }
          >
            {data.incomplete ? <TriangleAlert /> : <CheckCircle2 />}
            <strong>
              {data.incomplete
                ? '일부 업체 미수집'
                : data.expected === null
                  ? '참여 수 미확인'
                  : '수집 완료'}
            </strong>
            <span className="num">
              실제 {count(data.actual)} / 예상 {count(data.expected)}
            </span>
          </div>
          {data.rows.length ? (
            <>
              <div className="desktop table-scroll">
                <table>
                  <colgroup>
                    {[7, 23, 10, 18, 11, 7, 24].map((width, i) => (
                      <col key={i} style={{ width: width + '%' }} />
                    ))}
                  </colgroup>
                  <thead>
                    <tr>
                      <th scope="col">순위</th>
                      <th scope="col">업체 / 사업자번호</th>
                      <th scope="col">대표자</th>
                      <th scope="col" className="money">투찰금액</th>
                      <th scope="col" className="money">투찰률</th>
                      <th scope="col">낙찰</th>
                      <th scope="col">비고</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows.map((p) => (
                      <tr key={p.id}>
                        <td className="num">{count(p.rank)}</td>
                        <td>
                          {p.cmpnyNm}
                          <span className="sub num">{p.bsnsNo}</span>
                        </td>
                        <td>{p.ceoNm}</td>
                        <td className="num money">{formatKRW(p.bidAmt, true)}</td>
                        <td className="num money">{formatRate(p.bidRate)}</td>
                        <td>{p.sucsfYn === 'Y' ? '낙찰' : '—'}</td>
                        <td>{p.note || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="mobile records">
                {data.rows.map((p) => (
                  <li key={p.id}>
                    <span className="num">{count(p.rank)}위</span> <strong>{p.cmpnyNm}</strong>
                    {p.sucsfYn === 'Y' && <span className="badge success">낙찰</span>}
                    <p>
                      {p.ceoNm} · <span className="num">{p.bsnsNo}</span>
                    </p>
                    <div className="card-foot num">
                      <b>{formatKRW(p.bidAmt, true)}</b>
                      {formatRate(p.bidRate)}
                    </div>
                    {p.note && <p>{p.note}</p>}
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <EmptyState title="저장된 참여업체가 없습니다" />
          )}
        </>
      )}
    </Overlay>
  )
}
