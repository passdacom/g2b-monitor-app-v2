import { Inbox, RotateCw, TriangleAlert } from 'lucide-react'
import { errorText } from './ToastContainer'
export function EmptyState({
  title = '조회 결과가 없습니다',
  description,
}: {
  title?: string
  description?: string
}) {
  return (
    <div className="empty">
      <Inbox />
      <strong>{title}</strong>
      {description && <span>{description}</span>}
    </div>
  )
}
export function QueryState({
  query,
}: {
  query: { isPending: boolean; isError: boolean; error: unknown; refetch: () => unknown }
}) {
  if (query.isError)
    return (
      <div className="error-box" role="alert">
        <TriangleAlert />
        <span>{errorText(query.error)}</span>
        <button onClick={() => query.refetch()}>
          <RotateCw />
          다시 시도
        </button>
      </div>
    )
  if (query.isPending)
    return (
      <p className="loading" role="status">
        데이터를 불러오는 중…
      </p>
    )
  return null
}
