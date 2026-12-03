import { useState } from 'react'
import { LogIn } from 'lucide-react'
import { api } from '../../lib/api'
import type { User } from '../../lib/types'
import { Overlay } from '../common/Overlay'
import { errorText } from '../common/ToastContainer'
export function LoginModal({
  close,
  success,
}: {
  close: () => void
  success: (u: User) => Promise<void>
}) {
  const [name, setName] = useState(''),
    [pass, setPass] = useState(''),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  return (
    <Overlay title="로그인" close={close}>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault()
          setBusy(true)
          setError('')
          try {
            const user = await api<User>('/auth/login', 'POST', {
              username: name.trim(),
              password: pass,
            })
            await success(user)
            close()
          } catch (err) {
            setError(errorText(err))
          } finally {
            setBusy(false)
          }
        }}
      >
        <label className="field">
          아이디
          <input
            autoComplete="username"
            required
            maxLength={50}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="field">
          비밀번호
          <input
            type="password"
            autoComplete="current-password"
            required
            value={pass}
            onChange={(e) => setPass(e.target.value)}
          />
        </label>
        {error && (
          <p role="alert" className="error-box">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy}>
          <LogIn />
          {busy ? '로그인 중…' : '로그인'}
        </button>
      </form>
    </Overlay>
  )
}
