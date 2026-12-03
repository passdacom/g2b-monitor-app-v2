import { useEffect, useId, useState } from 'react'
import { ChevronDown, ListFilter, RotateCcw, Search, SlidersHorizontal } from 'lucide-react'
import type { Filters } from '../../hooks/useBids'
import { dateRange } from '../../lib/format'
export const divisions = [
  ['', '전체'],
  ['용역', '용역'],
  ['물품', '물품'],
  ['공사', '공사'],
  ['외자', '외자'],
] as const
export const statuses = [
  ['', '전체'],
  ['active', '진행 중'],
  ['closing', '마감 임박'],
  ['closed', '마감'],
] as const
export const sorts = [
  ['bid_clse_date', '마감일순'],
  ['bid_ntce_date', '공고일순'],
  ['presmpt_prce', '추정가격순'],
] as const
function Segments({
  label,
  items,
  value,
  set,
}: {
  label: string
  items: readonly (readonly [string, string])[]
  value: string
  set: (s: string) => void
}) {
  return (
    <div className="filter-field">
      <span className="field-name">{label}</span>
      <div className="segments" role="group" aria-label={label}>
        {items.map(([v, name]) => (
          <button key={v} aria-pressed={v === value} onClick={() => set(v)}>
            {name}
          </button>
        ))}
      </div>
    </div>
  )
}
interface Props {
  filters: Filters
  set: (patch: Partial<Filters>) => void
  reset: () => void
  award: boolean
  loggedIn: boolean
  keywords: () => void
}
export function FilterBar({ filters: f, set, reset, award, loggedIn, keywords }: Props) {
  const [search, draft] = useState(f.search)
  const [expanded, setExpanded] = useState(false)
  const optionsId = useId()
  const activeCount = [
    !award && f.bsns_div,
    !award && f.status,
    !award && f.sort !== 'bid_clse_date',
    f.start_date || f.end_date,
    loggedIn && f.use_keywords,
  ].filter(Boolean).length
  useEffect(() => draft(f.search), [f.search])
  return (
    <section className="filter-panel" aria-label="조회 조건">
      <div className="filter-top">
        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault()
            set({ search: search.trim() })
          }}
        >
          <Search />
          <input
            aria-label="공고 검색"
            type="search"
            placeholder="공고명, 공고번호 또는 기관명"
            value={search}
            onChange={(e) => draft(e.target.value)}
          />
          <button className="search-submit">검색</button>
        </form>
        <button
          className="quiet"
          onClick={() => {
            draft('')
            reset()
          }}
        >
          <RotateCcw />
          초기화
        </button>
      </div>
      <button
        type="button"
        className="filter-toggle"
        aria-expanded={expanded}
        aria-controls={optionsId}
        onClick={() => setExpanded(!expanded)}
      >
        조회 조건
        {activeCount > 0 && <span className="num">적용 {activeCount}</span>}
        <ChevronDown />
      </button>
      <div id={optionsId} className="filter-options">
        {!award && (
          <div className="filter-row">
            <Segments
              label="업무구분"
              items={divisions}
              value={f.bsns_div}
              set={(bsns_div) => set({ bsns_div })}
            />
            <Segments
              label="공고 상태"
              items={statuses}
              value={f.status}
              set={(status) => set({ status })}
            />
            <label className="sort-field">
              <span className="sr-only">정렬</span>
              <ListFilter />
              <select value={f.sort} onChange={(e) => set({ sort: e.target.value })}>
                {sorts.map(([v, t]) => (
                  <option value={v} key={v}>
                    {t}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
        <div className="filter-row date-row">
          <span className="field-name">{award ? '개찰 기간' : '공고 기간'}</span>
          <div className="date-inputs">
            <input
              className="num"
              type="date"
              aria-label="시작일"
              max={f.end_date || undefined}
              value={f.start_date}
              onChange={(e) => set({ start_date: e.target.value })}
            />
            <span>–</span>
            <input
              className="num"
              type="date"
              aria-label="종료일"
              min={f.start_date || undefined}
              value={f.end_date}
              onChange={(e) => set({ end_date: e.target.value })}
            />
          </div>
          <div className="presets">
            {[
              [7, '1주'],
              [14, '2주'],
              [30, '1개월'],
              [90, '3개월'],
            ].map(([n, name]) => {
              const range = dateRange(Number(n))
              return (
                <button
                  key={n}
                  aria-pressed={f.start_date === range.start_date && f.end_date === range.end_date}
                  onClick={() => set(range)}
                >
                  {name}
                </button>
              )
            })}
          </div>
          <div className="keyword-tools">
            <label className="check">
              <input
                type="checkbox"
                checked={loggedIn && f.use_keywords}
                disabled={!loggedIn}
                onChange={(e) => set({ use_keywords: e.target.checked })}
              />
              키워드 적용
            </label>
            <button className="quiet" onClick={keywords}>
              <SlidersHorizontal />
              키워드 관리
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
