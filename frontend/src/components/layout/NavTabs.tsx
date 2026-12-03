import { Bookmark, ClipboardList, Gavel, SlidersHorizontal } from 'lucide-react'
import type { Tab } from '../../lib/types'
const tabs = [
  { id: 'bids', name: '입찰공고', icon: ClipboardList },
  { id: 'successful', name: '낙찰정보', icon: Gavel },
  { id: 'favorites', name: '즐겨찾기', icon: Bookmark },
  { id: 'admin', name: '관리자 콘솔', icon: SlidersHorizontal },
] as const
export function NavTabs({
  tab,
  change,
  admin,
}: {
  tab: Tab
  change: (t: Tab) => void
  admin: boolean
}) {
  return (
    <nav className="nav" aria-label="업무 메뉴">
      {tabs
        .filter((t) => admin || t.id !== 'admin')
        .map(({ id, name, icon: Icon }) => (
          <button
            key={id}
            aria-current={tab === id ? 'page' : undefined}
            onClick={() => change(id)}
          >
            <Icon />
            {name}
          </button>
        ))}
    </nav>
  )
}
