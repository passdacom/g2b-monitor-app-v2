import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { CheckCircle2, CircleAlert, X } from 'lucide-react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
const ToastContext = createContext<(text: string, error?: boolean) => void>(() => {})
export const errorText = (error: unknown) =>
  error instanceof Error ? error.message : '요청을 처리하지 못했습니다'
export function ToastContainer({ children }: { children: ReactNode }) {
  const [toast, set] = useState<{ text: string; error: boolean } | null>(null)
  const element = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (toast) element.current?.showPopover?.()
  }, [toast])
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const notify = useCallback((text: string, error = false) => {
    clearTimeout(timer.current)
    set({ text, error })
    timer.current = setTimeout(() => set(null), error ? 9000 : 4500)
  }, [])
  useEffect(() => () => clearTimeout(timer.current), [])
  return (
    <ToastContext.Provider value={notify}>
      {children}
      {toast && (
        <div
          ref={element}
          popover="manual"
          className="toast"
          role={toast.error ? 'alert' : 'status'}
        >
          {toast.error ? <CircleAlert /> : <CheckCircle2 />}
          {toast.text}
          <button aria-label="알림 닫기" onClick={() => set(null)}>
            <X />
          </button>
        </div>
      )}
    </ToastContext.Provider>
  )
}
export function useAction() {
  const notify = useContext(ToastContext),
    cache = useQueryClient()
  const action = useMutation({
    mutationFn: (task: () => Promise<void>) => task(),
    onError: (e) => notify(errorText(e), true),
  })
  return { run: action.mutate, pending: action.isPending, notify, cache }
}
