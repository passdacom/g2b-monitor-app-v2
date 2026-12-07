import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from './lib/api'
import { useTheme } from './lib/theme'
import { isAdmin, type Award, type Settings, type Tab, type Theme, type User } from './lib/types'
import { useAuth, useGroups, useSettings } from './hooks/useAuth'
import { defaults, type Filters } from './hooks/useBids'
import { TerminalHeader } from './components/layout/TerminalHeader'
import { NavTabs } from './components/layout/NavTabs'
import { FilterBar } from './components/filters/FilterBar'
import { AuthNoticeBanner } from './components/filters/AuthNoticeBanner'
import { BidsView } from './components/bids/BidsView'
import { SuccessfulBidsView } from './components/bids/SuccessfulBidsView'
import { FavoritesView } from './components/bids/FavoritesView'
import { BidDetailDrawer } from './components/drawers/BidDetailDrawer'
import { KeywordDrawer } from './components/drawers/KeywordDrawer'
import { SimilarBidsModal } from './components/drawers/SimilarBidsModal'
import { ParticipationModal } from './components/drawers/ParticipationModal'
import { LoginModal } from './components/auth/LoginModal'
import { UserSettingsModal } from './components/auth/UserSettingsModal'
import { AdminConsole } from './components/admin/AdminConsole'
import { useAction } from './components/common/ToastContainer'
import { QueryState, EmptyState } from './components/common/EmptyState'
import { Overlay } from './components/common/Overlay'

function readBidParam() {
  const value = new URLSearchParams(window.location.search).get('bid')?.trim()
  return value || null
}

function writeBidParam(id: string | null) {
  const url = new URL(window.location.href)
  if (id) url.searchParams.set('bid', id)
  else url.searchParams.delete('bid')
  const next = url.pathname + url.search + url.hash
  if (next !== window.location.pathname + window.location.search + window.location.hash) {
    window.history.replaceState(null, '', next)
  }
}

function Workspace({
  user,
  setSession,
  authQuery,
}: {
  user: User | null
  setSession: (u: User | null) => Promise<void>
  authQuery: ReturnType<typeof useAuth>['me']
}) {
  const [tab, setTab] = useState<Tab>('bids'),
    [f, setF] = useState(() => defaults()),
    [page, setPage] = useState(1)
  const [modal, show] = useState<'login' | 'settings' | 'keywords' | null>(null),
    [no, setNo] = useState<string | null>(() => readBidParam()),
    [similar, setSimilar] = useState(false),
    [award, setAward] = useState<Award | null>(null)
  function open(id: string | null) {
    setNo(id)
    writeBidParam(id)
  }
  useEffect(() => {
    const syncBid = () => setNo(readBidParam())
    window.addEventListener('popstate', syncBid)
    return () => window.removeEventListener('popstate', syncBid)
  }, [])
  const a = useAction(),
    { setTheme } = useTheme(),
    prefs = useSettings(user),
    groups = useGroups(user)
  const initialized = useRef(false),
    filterTouched = useRef(false),
    themeTouched = useRef(false)
  useEffect(() => {
    if (prefs.data && !initialized.current) {
      initialized.current = true
      if (!filterTouched.current) setF(defaults(prefs.data))
      if (!themeTouched.current) setTheme(prefs.data.theme === 'light' ? 'light' : 'dark')
    }
  }, [prefs.data, setTheme])
  const fav = useQuery({
    queryKey: ['favorite-nos', user?.id],
    enabled: !!user,
    queryFn: ({ signal }) =>
      api<{ bidNtceNos: string[] }>('/favorites/list', 'GET', undefined, signal),
  })
  function filter(patch: Partial<Filters>) {
    filterTouched.current = true
    setF((old) => ({ ...old, ...patch }))
    setPage(1)
  }
  function changeTheme(theme: Theme) {
    themeTouched.current = true
    setTheme(theme)
    if (user)
      a.run(async () => {
        const s = await api<Settings>('/auth/settings', 'PUT', { theme })
        a.cache.setQueryData(['settings', user.id], s)
      })
  }
  function toggle(id: string) {
    if (!user) {
      show('login')
      return
    }
    a.run(async () => {
      if (tab === 'favorites' && !no) await api('/favorites/' + encodeURIComponent(id), 'DELETE')
      else await api('/favorites/toggle', 'POST', { bid_ntce_no: id })
      await Promise.all(
        [
          ['favorite-nos', user.id],
          ['favorites', user.id],
          ['detail', id],
        ].map((queryKey) => a.cache.invalidateQueries({ queryKey })),
      )
    })
  }
  const actions = { open, toggle, saved: fav.data?.bidNtceNos ?? [], busy: a.pending }
  const login = () => show('login')
  return (
    <>
      <TerminalHeader
        user={user}
        login={login}
        settings={() => show('settings')}
        logout={async () => {
          await api('/auth/logout', 'POST')
          await setSession(null)
        }}
        changeTheme={changeTheme}
        themeBusy={a.pending}
      />
      <main className="frame workspace">
        <NavTabs
          tab={tab}
          change={(t) => {
            setTab(t)
            setPage(1)
          }}
          admin={isAdmin(user)}
        />
        {authQuery.isError && <QueryState query={authQuery} />}{' '}
        {user && prefs.isError && <QueryState query={prefs} />}{' '}
        {user && fav.isError && <QueryState query={fav} />}
        {!authQuery.isPending && !user && <AuthNoticeBanner login={login} />}
        {(tab === 'bids' || tab === 'successful') && (
          <FilterBar
            filters={f}
            set={filter}
            reset={() => filter(defaults(prefs.data))}
            award={tab === 'successful'}
            loggedIn={!!user}
            keywords={() => show(user ? 'keywords' : 'login')}
          />
        )}
        {tab === 'bids' && (
          <BidsView f={f} page={page} setPage={setPage} user={user} {...actions} />
        )}
        {tab === 'successful' && (
          <SuccessfulBidsView f={f} page={page} setPage={setPage} user={user} open={setAward} />
        )}
        {tab === 'favorites' &&
          (user ? (
            <FavoritesView user={user} {...actions} />
          ) : (
            <section className="panel">
              <EmptyState
                title="개인 즐겨찾기"
                description="로그인한 계정의 관심 공고를 확인할 수 있습니다"
              />
            </section>
          ))}
        {tab === 'admin' && isAdmin(user) && <AdminConsole />}
      </main>
      {no && (
        <BidDetailDrawer
          key={no}
          no={no}
          userId={user?.id}
          close={() => open(null)}
          similar={() => setSimilar(true)}
          toggle={toggle}
          busy={a.pending}
        />
      )}
      {no && similar && (
        <SimilarBidsModal
          key={'similar-' + no}
          no={no}
          close={() => setSimilar(false)}
          open={(id) => {
            setSimilar(false)
            open(id)
          }}
        />
      )}
      {award && (
        <ParticipationModal bid={award} admin={isAdmin(user)} close={() => setAward(null)} />
      )}
      {modal === 'login' && <LoginModal close={() => show(null)} success={setSession} />}
      {modal === 'keywords' && user && <KeywordDrawer user={user} close={() => show(null)} />}
      {modal === 'settings' && user && !prefs.data && (
        <Overlay title="사용자 설정" close={() => show(null)}>
          <QueryState query={prefs} />
        </Overlay>
      )}
      {modal === 'settings' && user && prefs.data && (
        <UserSettingsModal
          settings={prefs.data}
          groups={groups.data ?? []}
          close={() => show(null)}
          saved={(s) => {
            a.cache.setQueryData(['settings', user.id], s)
            setTheme(s.theme)
            filter(defaults(s))
          }}
        />
      )}
    </>
  )
}
export default function App() {
  const { me, user, setSession } = useAuth()
  return <Workspace key={user?.id ?? 'guest'} user={user} setSession={setSession} authQuery={me} />
}
