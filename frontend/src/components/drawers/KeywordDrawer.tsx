import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Check, Copy, Plus, Trash2, X } from 'lucide-react'
import { api } from '../../lib/api'
import type { Group, Keywords, User } from '../../lib/types'
import { useGroups } from '../../hooks/useAuth'
import { useInvalidateKeywords } from '../../hooks/useBids'
import { Overlay } from '../common/Overlay'
import { QueryState } from '../common/EmptyState'
import { useAction } from '../common/ToastContainer'
export function KeywordDrawer({ user, close }: { user: User; close: () => void }) {
  const groups = useGroups(user),
    refresh = useInvalidateKeywords(),
    a = useAction()
  const [groupId, select] = useState<number | null>(null),
    [name, setName] = useState(''),
    [source, setSource] = useState('')
  const [word, setWord] = useState(''),
    [kind, setKind] = useState<'include' | 'exclude'>('include')
  const group =
    groups.data?.find((g) => g.id === groupId) ??
    groups.data?.find((g) => g.isActive) ??
    groups.data?.[0]
  const base = '/groups/' + group?.id
  const q = useQuery({
    queryKey: ['keywords', user.id, group?.id],
    enabled: !!group,
    queryFn: ({ signal }) => api<Keywords>(base + '/keywords', 'GET', undefined, signal),
  })
  const write = (path: string, method: string, body?: unknown, done?: () => void) =>
    a.run(async () => {
      await api(path, method, body)
      done?.()
      await refresh()
    })
  function deleteGroup(group: Group) {
    if (!window.confirm(group.groupName + ' 그룹과 키워드를 삭제할까요?')) return
    write('/groups/' + group.id, 'DELETE', undefined, () => {
      const remaining = a.cache.setQueryData<Group[]>(['groups', user.id], (current) =>
        current?.filter((g) => g.id !== group.id),
      )
      const fallback =
        remaining?.find((g) => g.isActive) ??
        remaining?.find((g) => g.groupName === '전체') ??
        remaining?.[0]
      select(fallback?.id ?? null)
      a.cache.removeQueries({ queryKey: ['keywords', user.id, group.id], exact: true })
    })
  }
  return (
    <Overlay title="키워드 관리" drawer close={close}>
      <section className="settings-section">
        <h3>키워드 그룹</h3>
        <QueryState query={groups} />
        <div className="group-list">
          {groups.data?.map((g) => (
            <button
              key={g.id}
              onClick={() => {
                select(g.id)
                setSource('')
              }}
              aria-pressed={g.id === group?.id}
            >
              {g.groupName}
              {g.isActive && (
                <span className="badge success">
                  <Check />
                  적용 중
                </span>
              )}
              <span className="num">{g.keywordCount}</span>
            </button>
          ))}
        </div>
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault()
            const groupName = name.trim()
            if (groupName)
              a.run(async () => {
                const g = await api<{ id: number }>('/groups', 'POST', { groupName })
                setName('')
                select(g.id)
                await refresh()
              })
          }}
        >
          <input
            aria-label="새 그룹 이름"
            placeholder="새 그룹 이름"
            maxLength={50}
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <button disabled={a.pending}>
            <Plus />
            그룹 추가
          </button>
        </form>
      </section>
      {group && (
        <>
          <section className="settings-section">
            <div className="section-heading">
              <h3>{group.groupName}</h3>
              <div className="tools">
                <button
                  disabled={a.pending || group.isActive}
                  onClick={() => write(base + '/activate', 'PUT')}
                >
                  <Check />
                  {group.isActive ? '적용 중' : '그룹 적용'}
                </button>
                <button
                  className="icon-btn"
                  aria-label="선택한 그룹 삭제"
                  disabled={a.pending || group.groupName === '전체'}
                  onClick={() => deleteGroup(group)}
                >
                  <Trash2 />
                </button>
              </div>
            </div>
            <label className="field">
              다른 그룹에서 복사
              <div className="inline-form">
                <select value={source} onChange={(e) => setSource(e.target.value)}>
                  <option value="">원본 그룹 선택</option>
                  {groups.data
                    ?.filter((g) => g.id !== group.id)
                    .map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.groupName}
                      </option>
                    ))}
                </select>
                <button
                  disabled={!source || Number(source) === group.id || a.pending}
                  onClick={() =>
                    a.run(async () => {
                      const r = await api<{ copiedCount: number }>(
                        base + '/copy-from/' + source,
                        'POST',
                      )
                      a.notify(r.copiedCount + '개 키워드를 복사했습니다')
                      await refresh()
                    })
                  }
                >
                  <Copy />
                  복사
                </button>
              </div>
            </label>
          </section>
          <section className="settings-section">
            <h3>키워드 편집</h3>
            <form
              className="inline-form"
              onSubmit={(e) => {
                e.preventDefault()
                if (word.trim())
                  write(
                    base + '/keywords',
                    'POST',
                    { keyword: word.trim(), keywordType: kind },
                    () => setWord(''),
                  )
              }}
            >
              <select
                aria-label="키워드 종류"
                value={kind}
                onChange={(e) => setKind(e.target.value as typeof kind)}
              >
                <option value="include">포함</option>
                <option value="exclude">제외</option>
              </select>
              <input
                aria-label="새 키워드"
                placeholder="키워드 입력"
                maxLength={100}
                required
                value={word}
                onChange={(e) => setWord(e.target.value)}
              />
              <button disabled={a.pending} className="primary">
                <Plus />
                추가
              </button>
            </form>
            <QueryState query={q} />
            {q.data &&
              (['include', 'exclude'] as const).map((type) => (
                <div className="keyword-block" key={type}>
                  <h4>
                    {type === 'include' ? '포함' : '제외'} 키워드{' '}
                    <span className="num">{q.data[type].length}</span>
                  </h4>
                  <div className="chips">
                    {q.data[type].length === 0 ? (
                      <span className="muted">등록된 키워드가 없습니다</span>
                    ) : (
                      q.data[type].map((k) => (
                        <div className={'chip ' + (k.isActive ? 'enabled' : '')} key={k.id}>
                          <button
                            aria-pressed={k.isActive}
                            disabled={a.pending}
                            onClick={() => write('/keywords/' + k.id + '/toggle', 'PUT')}
                          >
                            {k.keyword}
                          </button>
                          <button
                            aria-label={k.keyword + ' 삭제'}
                            disabled={a.pending}
                            onClick={() => write('/keywords/' + k.id, 'DELETE')}
                          >
                            <X />
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ))}
          </section>
        </>
      )}
    </Overlay>
  )
}
