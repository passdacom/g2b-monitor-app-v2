import { useEffect, useId, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'
export function Overlay({
  title,
  children,
  close,
  drawer = false,
  wide = false,
}: {
  title: string
  children: ReactNode
  close: () => void
  drawer?: boolean
  wide?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null),
    id = useId()
  useEffect(() => {
    const dialog = ref.current
    const previous = document.activeElement
    dialog?.showModal()
    return () => {
      dialog?.close()
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus()
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-modal="true"
      aria-labelledby={id}
      className={drawer ? 'sheet drawer' : wide ? 'sheet wide' : 'sheet'}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
      onClick={(e) => {
        if (e.target === ref.current) {
          const b = ref.current.getBoundingClientRect()
          if (
            e.clientX < b.left ||
            e.clientX > b.right ||
            e.clientY < b.top ||
            e.clientY > b.bottom
          )
            close()
        }
      }}
    >
      <header className="sheet-head">
        <h2 id={id}>{title}</h2>
        <button className="icon-btn" aria-label={title + ' 닫기'} onClick={close}>
          <X />
        </button>
      </header>
      <div className="sheet-body">{children}</div>
    </dialog>
  )
}
