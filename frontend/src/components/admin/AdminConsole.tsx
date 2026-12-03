import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  Copy,
  FileText,
  KeyRound,
  Pause,
  Play,
  RefreshCw,
  Save,
  Settings2,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-react'
import { api, params } from '../../lib/api'
import { count, dateRange, timestamp } from '../../lib/format'
import type { Job, Stats, User } from '../../lib/types'
import { EmptyState, QueryState } from '../common/EmptyState'
import { Overlay } from '../common/Overlay'
import { useAction } from '../common/ToastContainer'

function useAdminData<T>(path: string, interval?: number) {
  return useQuery({
    queryKey: ['admin', path],
    queryFn: ({ signal }) => api<T>('/admin/' + path, 'GET', undefined, signal),
    refetchInterval: interval,
  })
}
function Records({
  headers,
  rows,
}: {
  headers: string[]
  rows: { id: number; cells: ReactNode[] }[]
}) {
  if (!rows.length) return <EmptyState title="등록된 항목이 없습니다" />
  return (
    <>
      <div className="desktop table-scroll">
        <table>
          <thead>
            <tr>
              {headers.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                {r.cells.map((c, i) => (
                  <td key={headers[i]}>{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mobile records">
        {rows.map((r) => (
          <li key={r.id}>
            <dl className="facts">
              {r.cells.map((c, i) => (
                <div key={headers[i]}>
                  <dt>{headers[i]}</dt>
                  <dd>{c}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
    </>
  )
}
const jobTypes: Record<string, string> = {
  manual: '수동 수집',
  batch: '배치 수집',
  historical: '과거 자료',
  scheduled: '정기 수집',
  retry: '참여업체 재시도',
}
const jobStatus: Record<string, string> = {
  queued: '대기',
  running: '실행 중',
  stopped: '중지',
  completed: '완료',
  failed: '실패',
}
function Jobs() {
  const q = useAdminData<Job[]>('jobs?limit=30', 4000),
    a = useAction()
  const [kind, type] = useState('manual'),
    [range, setRange] = useState(() => dateRange(1)),
    [chunk, setChunk] = useState(7),
    [division, setDivision] = useState('')
  const [bids, setBids] = useState(true),
    [awards, setAwards] = useState(true)
  return (
    <>
      <section className="panel padded">
        <h3>수집 작업 등록</h3>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            a.run(async () => {
              const targets = [...(bids ? ['bids'] : []), ...(awards ? ['successful_bids'] : [])]
              const days =
                Math.round((Date.parse(range.end_date) - Date.parse(range.start_date)) / 86400000) +
                1
              const job = await api<Job>('/admin/jobs/crawl', 'POST', {
                jobType: kind,
                startDate: range.start_date,
                endDate: range.end_date,
                days,
                chunkDays: chunk,
                targets,
                bsnsDivCd: division || null,
              })
              a.notify('작업 #' + job.id + '을 등록했습니다')
              await q.refetch()
            })
          }}
        >
          <div className="form-grid job-form">
            <label className="field">
              작업 유형
              <select value={kind} onChange={(e) => type(e.target.value)}>
                {['manual', 'batch', 'historical'].map((k) => (
                  <option key={k} value={k}>
                    {jobTypes[k]}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              시작일
              <input
                className="num"
                required
                type="date"
                max={range.end_date}
                value={range.start_date}
                onChange={(e) => setRange({ ...range, start_date: e.target.value })}
              />
            </label>
            <label className="field">
              종료일
              <input
                className="num"
                required
                type="date"
                min={range.start_date}
                value={range.end_date}
                onChange={(e) => setRange({ ...range, end_date: e.target.value })}
              />
            </label>
            <label className="field">
              분할 단위 (일)
              <input
                required
                className="num"
                type="number"
                min={1}
                max={31}
                value={chunk}
                onChange={(e) => setChunk(Number(e.target.value))}
              />
            </label>
            <label className="field">
              공고 업무구분
              <select value={division} onChange={(e) => setDivision(e.target.value)}>
                {[
                  ['', '전체'],
                  ['5', '용역'],
                  ['1', '물품'],
                  ['3', '공사'],
                  ['2', '외자'],
                ].map(([v, t]) => (
                  <option key={v} value={v}>
                    {t}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="section-heading">
            <div className="tools">
              <label className="check">
                <input type="checkbox" checked={bids} onChange={(e) => setBids(e.target.checked)} />
                입찰공고
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={awards}
                  onChange={(e) => setAwards(e.target.checked)}
                />
                낙찰정보
              </label>
            </div>
            <button className="primary" disabled={a.pending || (!bids && !awards)}>
              <Play />
              작업 등록
            </button>
          </div>
        </form>
      </section>
      <section className="panel">
        <div className="panel-head">
          <h3>수집 작업 이력</h3>
          <button onClick={() => q.refetch()}>
            <RefreshCw />
            새로고침
          </button>
        </div>
        <QueryState query={q} />
        {q.data && (
          <Records
            headers={['작업', '유형', '상태', '진행 상황', '등록 시각', '제어']}
            rows={q.data.map((j) => ({
              id: j.id,
              cells: [
                <span className="num">#{j.id}</span>,
                jobTypes[j.jobType] || j.jobType,
                <span
                  className={
                    'badge ' +
                    ({ failed: 'danger', completed: 'success', running: 'active' }[j.status] ||
                      'neutral')
                  }
                >
                  {jobStatus[j.status] || j.status}
                </span>,
                <div>
                  {j.errorMessage || j.progressJson.target?.toString() || '—'}
                  <span className="sub num">
                    {j.progressJson.page != null
                      ? String(j.progressJson.page) +
                        ' / ' +
                        String(j.progressJson.total_pages ?? '—')
                      : j.progressJson.attempts != null
                        ? '시도 ' + String(j.progressJson.attempts)
                        : ''}
                  </span>
                </div>,
                <span className="num">{timestamp(j.createdAt)}</span>,
                ['running', 'queued'].includes(j.status) ? (
                  <button
                    disabled={a.pending || j.cancelRequested}
                    onClick={() =>
                      a.run(async () => {
                        await api('/admin/jobs/' + j.id + '/stop', 'POST')
                        await q.refetch()
                      })
                    }
                  >
                    <Pause />
                    {j.cancelRequested ? '중지 요청됨' : '중지'}
                  </button>
                ) : (
                  '—'
                ),
              ],
            }))}
          />
        )}
      </section>
    </>
  )
}
function Accounts() {
  const q = useAdminData<User[]>('users'),
    a = useAction()
  const [edit, setEdit] = useState<User | 'new' | null>(null),
    [name, setName] = useState(''),
    [display, setDisplay] = useState(''),
    [pass, setPass] = useState(''),
    [role, setRole] = useState('user')
  function open(u: User | 'new') {
    setName('')
    setDisplay('')
    setPass('')
    setRole('user')
    setEdit(u)
  }
  return (
    <section className="panel">
      <div className="panel-head">
        <h3>사용자 관리</h3>
        <button onClick={() => open('new')}>
          <UserPlus />
          사용자 추가
        </button>
      </div>
      <QueryState query={q} />
      {q.data && (
        <Records
          headers={['아이디', '표시 이름', '권한', '생성일', '계정 관리']}
          rows={q.data.map((u) => ({
            id: u.id,
            cells: [
              u.username,
              u.displayName || '—',
              u.role === 'admin' || u.username === 'admin' ? '관리자' : '사용자',
              <span className="num">{timestamp(u.createdAt)}</span>,
              <div className="tools">
                <button aria-label={u.username + ' 비밀번호 변경'} onClick={() => open(u)}>
                  <KeyRound />
                </button>
                <button
                  aria-label={u.username + '에게 키워드 복사'}
                  disabled={a.pending}
                  onClick={() =>
                    a.run(async () => {
                      const r = await api<{ copiedCount: number }>(
                        '/admin/users/' + u.id + '/copy-keywords',
                        'POST',
                      )
                      a.notify(r.copiedCount + '개 키워드를 복사했습니다')
                    })
                  }
                >
                  <Copy />
                </button>
                <button
                  aria-label={u.username + ' 삭제'}
                  disabled={a.pending || u.username === 'admin'}
                  onClick={() => {
                    if (confirm(u.username + ' 계정을 삭제할까요?'))
                      a.run(async () => {
                        await api('/admin/users/' + u.id, 'DELETE')
                        await q.refetch()
                      })
                  }}
                >
                  <Trash2 />
                </button>
              </div>,
            ],
          }))}
        />
      )}
      {edit && (
        <Overlay
          title={edit === 'new' ? '사용자 추가' : edit.username + ' 비밀번호 변경'}
          close={() => setEdit(null)}
        >
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault()
              a.run(async () => {
                if (edit === 'new')
                  await api('/admin/users', 'POST', {
                    username: name.trim(),
                    displayName: display.trim() || name.trim(),
                    password: pass,
                    role,
                  })
                else await api('/admin/users/' + edit.id + '/password', 'PUT', { password: pass })
                setPass('')
                setEdit(null)
                a.notify('계정 정보를 저장했습니다')
                await q.refetch()
              })
            }}
          >
            {edit === 'new' && (
              <>
                <label className="field">
                  아이디
                  <input
                    required
                    maxLength={50}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <label className="field">
                  표시 이름
                  <input
                    maxLength={100}
                    value={display}
                    onChange={(e) => setDisplay(e.target.value)}
                  />
                </label>
                <label className="field">
                  권한
                  <select value={role} onChange={(e) => setRole(e.target.value)}>
                    <option value="user">사용자</option>
                    <option value="admin">관리자</option>
                  </select>
                </label>
              </>
            )}
            <label className="field">
              새 비밀번호
              <input
                type="password"
                autoComplete="new-password"
                required
                maxLength={1024}
                value={pass}
                onChange={(e) => setPass(e.target.value)}
              />
            </label>
            <button className="primary" disabled={a.pending}>
              <Save />
              저장
            </button>
          </form>
        </Overlay>
      )}
    </section>
  )
}
function SystemOptions() {
  const q = useAdminData<{ max_future_days: number }>('settings'),
    a = useAction(),
    [value, set] = useState<string | null>(null)
  return (
    <section className="panel padded">
      <h3>수집 설정</h3>
      <QueryState query={q} />
      {q.data && (
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault()
            a.run(async () => {
              await api('/admin/settings', 'POST', {
                maxFutureDays: Number(value ?? q.data.max_future_days),
              })
              await q.refetch()
              set(null)
              a.notify('수집 설정을 저장했습니다')
            })
          }}
        >
          <label className="field">
            미래 공고 수집 허용 기간 (일)
            <input
              className="num"
              type="number"
              required
              min={0}
              max={36500}
              value={value ?? q.data.max_future_days}
              onChange={(e) => set(e.target.value)}
            />
          </label>
          <button disabled={a.pending}>
            <Save />
            저장
          </button>
        </form>
      )}
    </section>
  )
}
function LogViewer() {
  const [type, set] = useState('app'),
    a = useAction(),
    q = useAdminData<{ content: string }>('logs' + params({ type, lines: 500 }))
  return (
    <section className="panel">
      <div className="panel-head">
        <h3>시스템 로그</h3>
        <div className="tools">
          <select aria-label="로그 종류" value={type} onChange={(e) => set(e.target.value)}>
            {['app', 'worker', 'crawl'].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <button aria-label="로그 새로고침" onClick={() => q.refetch()}>
            <RefreshCw />
          </button>
          <button
            disabled={a.pending}
            onClick={() => {
              if (confirm(type + ' 로그 내용을 지울까요?'))
                a.run(async () => {
                  await api('/admin/logs/clear', 'POST', { type })
                  await q.refetch()
                })
            }}
          >
            <Trash2 />
            비우기
          </button>
        </div>
      </div>
      <QueryState query={q} />
      {q.data && <pre className="log num">{q.data.content || '기록된 로그가 없습니다'}</pre>}
    </section>
  )
}
export function AdminConsole() {
  const [tab, set] = useState('jobs'),
    stats = useAdminData<Stats>('stats', 15000),
    ver = useAdminData<{ version: string }>('version')
  const s = stats.data
  const heartbeat = s?.workerHeartbeat ? Date.now() - Date.parse(s.workerHeartbeat) : Infinity
  const fresh = Number.isFinite(heartbeat) && heartbeat >= 0 && heartbeat <= 60000
  return (
    <section className="admin stack">
      <div className="section-heading">
        <h2>관리자 콘솔</h2>
        {ver.data && <span className="tag num">v{ver.data.version}</span>}
      </div>
      {ver.isError && <QueryState query={ver} />}
      <QueryState query={stats} />
      {s && (
        <section className="panel padded">
          <div className="section-heading">
            <h3>시스템 상태</h3>
            <span className={'badge ' + (fresh ? 'success' : 'warning')}>
              워커 {fresh ? '정상' : '응답 확인 필요'}
            </span>
          </div>
          <dl className="mini-kpis">
            {[
              ['사용자', s.totalUsers],
              ['누적 낙찰', s.totalSuccessful],
              ['참여업체 기록', s.totalParticipations],
              ['오늘 개찰', s.todaySuccessful],
            ].map(([t, n]) => (
              <div key={t}>
                <dt>{t}</dt>
                <dd className="num">{count(n as number)}</dd>
              </div>
            ))}
          </dl>
          <div className="sync">
            워커 응답 <time className="num">{timestamp(s.workerHeartbeat)}</time>
            {s.latestJob && (
              <span>
                최근 작업 <b className="num">#{s.latestJob.id}</b> · {jobStatus[s.latestJob.status]}
              </span>
            )}
          </div>
        </section>
      )}
      <nav className="admin-nav" aria-label="관리자 메뉴">
        {[
          { id: 'jobs', name: '수집 작업', icon: Activity },
          { id: 'users', name: '사용자', icon: Users },
          { id: 'settings', name: '설정', icon: Settings2 },
          { id: 'logs', name: '로그', icon: FileText },
        ].map(({ id, name, icon: I }) => (
          <button key={id} aria-pressed={id === tab} onClick={() => set(id)}>
            <I />
            {name}
          </button>
        ))}
      </nav>
      {tab === 'jobs' ? (
        <Jobs />
      ) : tab === 'users' ? (
        <Accounts />
      ) : tab === 'settings' ? (
        <SystemOptions />
      ) : (
        <LogViewer />
      )}
    </section>
  )
}
