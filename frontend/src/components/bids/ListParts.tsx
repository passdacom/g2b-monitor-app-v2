import { useEffect } from 'react'
import { Bookmark, ChevronLeft, ChevronRight } from 'lucide-react'
import { count } from '../../lib/format'
export function BookmarkButton({
  no,
  selected,
  toggle,
  disabled,
}: {
  no: string
  selected: boolean
  toggle: (no: string) => void
  disabled?: boolean
}) {
  return (
    <button
      className={'icon-btn bookmark ' + (selected ? 'saved' : '')}
      aria-label={no + (selected ? ' 즐겨찾기 해제' : ' 즐겨찾기 추가')}
      aria-pressed={selected}
      disabled={disabled}
      onClick={() => toggle(no)}
    >
      <Bookmark />
    </button>
  )
}
export function Pagination({
  page,
  total,
  size,
  set,
}: {
  page: number
  total: number
  size: number
  set: (p: number) => void
}) {
  const pages = Math.ceil(total / size)
  useEffect(() => {
    const last = Math.max(1, pages)
    if (page > last) set(last)
  }, [page, pages, set])
  return (
    <footer className="page-bar">
      <span className="num">
        {count(total ? (page - 1) * size + 1 : 0)}–{count(Math.min(page * size, total))} /{' '}
        {count(total)}
      </span>
      <div>
        <button
          className="icon-btn"
          aria-label="이전 페이지"
          disabled={page <= 1}
          onClick={() => set(page - 1)}
        >
          <ChevronLeft />
        </button>
        <span className="num">
          {count(page)} / {count(Math.max(pages, 1))}
        </span>
        <button
          className="icon-btn"
          aria-label="다음 페이지"
          disabled={page >= pages}
          onClick={() => set(page + 1)}
        >
          <ChevronRight />
        </button>
      </div>
    </footer>
  )
}
