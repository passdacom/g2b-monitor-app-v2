import { ArrowRight, LockKeyhole } from 'lucide-react'
export function AuthNoticeBanner({ login }: { login: () => void }) {
  return (
    <aside className="notice auth-banner">
      <LockKeyhole />
      <span>키워드 그룹과 즐겨찾기는 로그인 후 이용하세요</span>
      <button onClick={login}>
        로그인
        <ArrowRight />
      </button>
    </aside>
  )
}
