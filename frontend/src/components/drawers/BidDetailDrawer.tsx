import { useQuery } from '@tanstack/react-query'
import { Bookmark, ExternalLink, Layers } from 'lucide-react'
import { api, bidPath } from '../../lib/api'
import { dateTime, formatKRW, safeUrl, timestamp } from '../../lib/format'
import type { Bid } from '../../lib/types'
import { Overlay } from '../common/Overlay'
import { QueryState } from '../common/EmptyState'
import { StatusBadge } from '../common/StatusBadge'
export function ExternalBidLink({ value }: { value: string | null | undefined }) {
  const url = safeUrl(value)
  return url ? (
    <a className="button" href={url} target="_blank" rel="noopener noreferrer">
      나라장터 원문
      <ExternalLink />
    </a>
  ) : null
}
export function BidDetailDrawer({
  no,
  userId,
  close,
  similar,
  toggle,
  busy,
}: {
  no: string
  userId: number | undefined
  close: () => void
  similar: () => void
  toggle: (no: string) => void
  busy: boolean
}) {
  const q = useQuery({
      queryKey: ['detail', no, userId ?? null],
      queryFn: ({ signal }) =>
        api<Bid & { isFavorite: boolean }>(bidPath(no), 'GET', undefined, signal),
    }),
    b = q.data
  return (
    <Overlay title="공고 상세" drawer close={close}>
      <QueryState query={q} />
      {b && (
        <>
          <div className="detail-title">
            <div className="tools">
              <span className="tag">{b.bsnsDivNm || '미분류'}</span>
              <StatusBadge date={b.bidClseDate} />
            </div>
            <p className="num muted">
              {b.bidNtceNo} {b.bidNtceOrd && ' / ' + b.bidNtceOrd}
            </p>
            <h3>{b.bidNtceNm || no}</h3>
            <p>{b.ntceInsttNm}</p>
          </div>
          <div className="tools action-row">
            <ExternalBidLink value={b.bidNtceUrl} />
            <button onClick={() => toggle(no)} aria-pressed={b.isFavorite} disabled={busy}>
              <Bookmark />
              {b.isFavorite ? '즐겨찾기 해제' : '즐겨찾기 추가'}
            </button>
            <button onClick={similar}>
              <Layers />
              유사 공고
            </button>
          </div>
          <dl className="amounts">
            {[
              ['배정예산', b.asignBdgtAmt],
              ['추정가격', b.presmptPrce],
            ].map(([name, n]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd className="num">{formatKRW(n as number | null)}</dd>
                <small className="num">{formatKRW(n as number | null, true)}</small>
              </div>
            ))}
          </dl>
          {[
            {
              title: '입찰 일정',
              numeric: true,
              items: [
                ['공고일시', dateTime(b.bidNtceDate, b.bidNtceBgn)],
                ['입찰 개시', dateTime(b.bidBeginDate, b.bidBeginTm)],
                ['입찰 마감', dateTime(b.bidClseDate, b.bidClseTm)],
                ['개찰 일시', dateTime(b.opengDate, b.opengTm)],
                ['수집 시각', timestamp(b.createdAt)],
              ],
            },
            {
              title: '기관 및 담당자',
              items: [
                ['공고기관', b.ntceInsttNm],
                ['공고기관 코드', b.ntceInsttCd],
                ['수요기관', b.dmndInsttNm],
                ['수요기관 코드', b.dmndInsttCd],
                ['담당자', b.ntceInsttOfclNm],
                ['연락처', b.ntceInsttOfclTel],
                ['이메일', b.ntceInsttOfclEmail],
              ],
            },
            {
              title: '계약 조건',
              items: [
                ['공고 상태', b.bidNtceSttusNm],
                ['계약 상태', b.cntrctCnclsSttusNm],
                ['계약 방법', b.cntrctCnclsMthdNm],
                ['낙찰자 결정', b.bidwinrDcsnMthdNm],
                ['전자입찰', b.elctrnBidYn],
                ['국제입찰', b.intrntnlBidYn],
              ],
            },
          ].map((section) => (
            <section className="settings-section" key={section.title}>
              <h3>{section.title}</h3>
              <dl className="facts">
                {section.items.map(([name, v]) => (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd className={section.numeric ? 'num' : ''}>{v || '—'}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </>
      )}
    </Overlay>
  )
}
