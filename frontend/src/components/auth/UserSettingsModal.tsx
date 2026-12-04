import { useState } from 'react'
import { BookOpen, Save } from 'lucide-react'
import type { Group, Settings, Theme } from '../../lib/types'
import { api } from '../../lib/api'
import { useTheme } from '../../lib/theme'
import { divisions, sorts, statuses } from '../filters/FilterBar'
import { Overlay } from '../common/Overlay'
import { useAction } from '../common/ToastContainer'
export function UserSettingsModal({
  settings: s,
  groups,
  close,
  saved,
}: {
  settings: Settings
  groups: Group[]
  close: () => void
  saved: (s: Settings) => void
}) {
  const { theme } = useTheme()
  const [v, set] = useState({ ...s, theme }),
    [guide, show] = useState(false),
    a = useAction()
  function update<K extends keyof Settings>(k: K, value: Settings[K]) {
    set((old) => ({ ...old, [k]: value }))
  }
  return (
    <>
      <Overlay title="사용자 설정" close={close}>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            a.run(async () => {
              const body = {
                defaultBsnsDiv: v.defaultBsnsDiv,
                defaultStatus: v.defaultStatus,
                defaultSort: v.defaultSort,
                defaultUseKeywords: v.defaultUseKeywords,
                defaultDateRange: v.defaultDateRange,
                theme: v.theme,
                telegramEnabled: v.telegramEnabled,
                telegramChatId: (v.telegramChatId || '').trim(),
                telegramGroupId: v.telegramGroupId,
              }
              const result = await api<Settings>('/auth/settings', 'PUT', body)
              saved(result)
              a.notify('설정을 저장했습니다')
              close()
            })
          }}
        >
          <section className="settings-section">
            <h3>기본 조회 조건</h3>
            <div className="form-grid">
              {(
                [
                  { key: 'defaultBsnsDiv', name: '업무구분', items: divisions },
                  { key: 'defaultStatus', name: '공고 상태', items: statuses },
                  { key: 'defaultSort', name: '정렬', items: sorts },
                ] as const
              ).map(({ key, name, items }) => (
                <label className="field" key={key}>
                  {name}
                  <select value={v[key]} onChange={(e) => update(key, e.target.value)}>
                    {items.map(([k, t]) => (
                      <option key={k} value={k}>
                        {t}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
              <label className="field">
                조회 기간 (일 · 0은 전체)
                <input
                  type="number"
                  required
                  min={0}
                  max={36500}
                  value={v.defaultDateRange}
                  onChange={(e) => update('defaultDateRange', Number(e.target.value))}
                />
              </label>
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={v.defaultUseKeywords}
                onChange={(e) => update('defaultUseKeywords', e.target.checked)}
              />
              기본 키워드 필터 적용
            </label>
          </section>
          <label className="field">
            화면 테마
            <select value={v.theme} onChange={(e) => update('theme', e.target.value as Theme)}>
              <option value="dark">다크 모드</option>
              <option value="light">라이트 모드</option>
            </select>
          </label>
          <section className="settings-section">
            <div className="section-heading">
              <h3>텔레그램 알림</h3>
              <button type="button" onClick={() => show(true)}>
                <BookOpen />
                설정 안내
              </button>
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={v.telegramEnabled}
                onChange={(e) => update('telegramEnabled', e.target.checked)}
              />
              새 공고 알림 받기
            </label>
            <label className="field">
              Telegram Chat ID
              <input
                required={v.telegramEnabled}
                maxLength={500}
                placeholder="예: 123456789, 987654321 (쉼표로 여러 ID 입력 가능)"
                value={v.telegramChatId || ''}
                onChange={(e) => update('telegramChatId', e.target.value)}
              />
            </label>
            <label className="field">
              알림 그룹
              <select
                required={v.telegramEnabled}
                value={v.telegramGroupId ?? ''}
                onChange={(e) =>
                  update('telegramGroupId', e.target.value ? Number(e.target.value) : null)
                }
              >
                <option value="">그룹 선택</option>
                {groups.map((g) => (
                  <option value={g.id} key={g.id}>
                    {g.groupName}
                  </option>
                ))}
              </select>
            </label>
          </section>
          <button className="primary" disabled={a.pending}>
            <Save />
            설정 저장
          </button>
        </form>
      </Overlay>
      {guide && (
        <Overlay title="텔레그램 알림 설정 안내" close={() => show(false)}>
          <ol className="guide">
            <li>
              <strong>알림 봇 시작</strong>
              <p>관리자가 안내한 나라장터 알림 봇을 텔레그램에서 열고 시작을 누르세요</p>
            </li>
            <li>
              <strong>Chat ID 확인</strong>
              <p>개인 수신자는 각자 알림 봇에서 /start를 누른 뒤 @userinfobot에서 개인 Chat ID를 확인하세요. 그룹으로 받으려면 해당 그룹에 알림 봇을 추가하세요.</p>
            </li>
            <li>
              <strong>수신 조건 저장</strong>
              <p>개인·그룹 Chat ID를 쉼표로 구분해 입력하면 모두 같은 알림을 받습니다. 키워드 그룹을 선택하고 새 공고 알림을 켠 뒤 설정을 저장하세요.</p>
            </li>
          </ol>
        </Overlay>
      )}
    </>
  )
}
