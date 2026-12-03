import {
  ArrowDownToLine,
  ChartNoAxesColumnIncreasing,
  Layers,
  LogIn,
  LogOut,
  Moon,
  Settings2,
  Sun,
} from 'lucide-react'
import { api } from '../../lib/api'
import { count, timestamp } from '../../lib/format'
import { useTheme } from '../../lib/theme'
import type { User, Theme } from '../../lib/types'
import { useGroups } from '../../hooks/useAuth'
import { useSummary, useInvalidateKeywords } from '../../hooks/useBids'
import { QueryState } from '../common/EmptyState'
import { useAction } from '../common/ToastContainer'
interface Props {
  themeBusy: boolean
  user: User | null
  login: () => void
  settings: () => void
  logout: () => Promise<void>
  changeTheme: (t: Theme) => void
}
export function TerminalHeader({ user, login, settings, logout, changeTheme, themeBusy }: Props) {
  const { theme } = useTheme(),
    summary = useSummary(),
    groups = useGroups(user),
    action = useAction(),
    refresh = useInvalidateKeywords()
  const active = groups.data?.find((g) => g.isActive)
  const stats = [
    { label: '전체 공고', value: summary.data?.totalBids },
    { label: '진행 중', value: summary.data?.activeBids },
    { label: '마감 임박', value: summary.data?.closingBids, urgent: true },
    { label: '오늘 공고', value: summary.data?.todayBids },
  ]
  return (
    <header className="terminal">
      <div className="mast">
        <div className="frame mast-inner">
          <div className="brand">
            <span className="mark">
              <ChartNoAxesColumnIncreasing />
            </span>
            <span>
              G2B <b>Monitor</b>
            </span>
            <span className="brand-sub">나라장터 조달 모니터</span>
          </div>
          <div className="tools">
            {user && (
              <label className="group-select">
                <Layers />
                <span className="sr-only">활성 키워드 그룹</span>
                <select
                  value={active?.id ?? ''}
                  disabled={action.pending || !groups.data?.length}
                  onChange={(e) => {
                    const id = e.target.value
                    action.run(async () => {
                      await api('/groups/' + id + '/activate', 'PUT')
                      await refresh()
                    })
                  }}
                >
                  <option disabled value="">
                    그룹 선택
                  </option>
                  {groups.data?.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.groupName}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <button
              className="icon-btn"
              disabled={themeBusy}
              aria-label={theme === 'dark' ? '라이트 모드' : '다크 모드'}
              onClick={() => changeTheme(theme === 'dark' ? 'light' : 'dark')}
            >
              {theme === 'dark' ? <Sun /> : <Moon />}
            </button>
            {user ? (
              <>
                <button className="quiet" onClick={settings}>
                  <Settings2 />
                  <span>{user.displayName || user.username}</span>
                </button>
                <button
                  aria-label="로그아웃"
                  className="icon-btn"
                  disabled={action.pending}
                  onClick={() => action.run(logout)}
                >
                  <LogOut />
                </button>
              </>
            ) : (
              <button className="quiet" onClick={login}>
                <LogIn />
                로그인
              </button>
            )}
          </div>
        </div>
      </div>
      <div className="frame overview">
        <div className="overview-heading">
          <h1>조달 현황</h1>
          <span className="sync">
            <ArrowDownToLine />
            최근 동기화 <time className="num">{timestamp(summary.data?.lastSyncAt)}</time>
          </span>
        </div>
        <dl className="ticker">
          {stats.map(({ label, value, urgent }) => (
            <div key={label} className={urgent ? 'metric warning-text' : 'metric'}>
              <dt>{label}</dt>
              <dd className="num">
                {count(value)}
                <small>건</small>
              </dd>
            </div>
          ))}
        </dl>
        {summary.isError && <QueryState query={summary} />}{' '}
        {user && groups.isError && <QueryState query={groups} />}
      </div>
    </header>
  )
}
