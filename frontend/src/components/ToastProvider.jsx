import { useCallback, useEffect, useMemo, useState } from 'react'
import { CheckCircle2, TriangleAlert } from 'lucide-react'
import { ToastContext } from '../hooks/toastContext'

const SUCCESS_SECONDS = 7

// A large message at the top of the screen for things people must not miss, like "saved".
// Good news closes itself after a few seconds. Problems stay until the person presses OK.
export default function ToastProvider({ children }) {
  const [toast, setToast] = useState(null)

  const show = useCallback((kind, title, detail) => setToast({ id: Date.now(), kind, title, detail }), [])
  const api = useMemo(
    () => ({
      success: (title, detail) => show('success', title, detail),
      error: (title, detail) => show('error', title, detail),
    }),
    [show],
  )

  useEffect(() => {
    if (!toast || toast.kind !== 'success') return
    const t = setTimeout(() => setToast(null), SUCCESS_SECONDS * 1000)
    return () => clearTimeout(t)
  }, [toast])

  const ok = toast?.kind === 'success'
  const Icon = ok ? CheckCircle2 : TriangleAlert

  return (
    <ToastContext.Provider value={api}>
      {children}
      {toast && (
        <div className="pointer-events-none fixed inset-x-0 top-20 z-50 flex justify-center px-4">
          <div
            key={toast.id}
            role={ok ? 'status' : 'alert'}
            className={`fade-in pointer-events-auto flex w-full max-w-lg items-center gap-4 rounded-2xl p-5 shadow-2xl ${
              ok ? 'bg-ok text-paper' : 'bg-alert text-paper'
            }`}
          >
            <Icon size={44} className="shrink-0" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <p className="font-display text-2xl font-bold leading-tight">{toast.title}</p>
              {toast.detail && <p className="mt-1 text-lg">{toast.detail}</p>}
            </div>
            <button
              type="button"
              onClick={() => setToast(null)}
              className="shrink-0 rounded-lg border-2 border-current px-4 py-2 text-lg font-bold"
            >
              OK
            </button>
          </div>
        </div>
      )}
    </ToastContext.Provider>
  )
}
