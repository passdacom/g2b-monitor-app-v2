import { formatDDay } from '../../lib/format'
export function StatusBadge({ date }: { date?: string | null }) {
  const text = formatDDay(date)
  const kind =
    text === '마감'
      ? 'neutral'
      : text === 'D-Day' || Number(text.slice(2)) <= 3
        ? 'warning'
        : 'success'
  return <span className={'badge num ' + kind}>{text}</span>
}
