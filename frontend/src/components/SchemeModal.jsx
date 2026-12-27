import { useEffect, useRef, useState } from 'react'
import { ChevronDown, X } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { api } from '../lib/api'

// Pop-up over the dashboard: a bottom sheet on phones, a centred box on larger screens.
export default function SchemeModal({ subject, onClose }) {
  const { reload } = useAuth()
  const ref = useRef(null)
  const [state, setState] = useState({ data: null, error: '' })

  useEffect(() => {
    const dialog = ref.current
    if (!dialog.open) dialog.showModal() // traps focus and closes on Esc
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = ''
    }
  }, [])

  useEffect(() => {
    let current = true
    api(`/dashboard/student/scheme/${subject.id}/`)
      .then((data) => current && setState({ data, error: '' }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ data: null, error: ex.message })
      })
    return () => {
      current = false
    }
  }, [subject.id, reload])

  const { data, error } = state

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      // A click on the dimmed background lands on the dialog element itself.
      onClick={(e) => e.target === ref.current && ref.current.close()}
      aria-labelledby="scheme-title"
      className="m-0 mt-auto max-h-[85dvh] w-full max-w-full overflow-hidden rounded-t-2xl bg-surface p-0 text-ink backdrop:bg-black/50 sm:m-auto sm:max-w-lg sm:rounded-2xl"
    >
      <div className="flex max-h-[85dvh] flex-col">
        <header className="flex items-start justify-between gap-3 bg-board px-5 py-4 text-chalk">
          <div>
            <h2 id="scheme-title" className="text-xl font-bold">{subject.name}</h2>
            <p className="text-sm text-chalk-muted">Scheme of work</p>
          </div>
          <button type="button" onClick={() => ref.current.close()} aria-label="Close" className="rounded-lg p-1">
            <X size={22} aria-hidden="true" />
          </button>
        </header>

        <div className="overflow-y-auto px-5 py-4">
          {error && <p role="alert" className="text-alert">{error}</p>}
          {!error && !data && <p role="status" className="text-muted">Loading</p>}
          {data && data.weeks.length === 0 && (
            <p className="text-muted">The scheme of work for this subject has not been added yet.</p>
          )}
          {data && data.books.length > 0 && (
            <div className="mb-4">
              <h3 className="font-bold">Recommended books</h3>
              <ul className="list-disc pl-5">
                {data.books.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            </div>
          )}
          {data && data.weeks.length > 0 && (
            <ol className="divide-y divide-rule border-y border-rule">
              {data.weeks.map((w) => {
                const now = w.number === data.week
                const more = w.details || w.objectives
                const title = (
                  <>
                    <span className="w-16 shrink-0 text-sm font-bold text-muted">Week {w.number}</span>
                    <span className="min-w-0 flex-1 font-semibold">{w.topic}</span>
                    {now && <span className="shrink-0 rounded-full bg-mark px-2 py-0.5 text-xs font-bold text-mark-ink">This week</span>}
                  </>
                )
                return (
                  <li key={w.number} className={now ? 'bg-mark/20' : ''}>
                    {more ? (
                      <details open={now} className="group">
                        <summary className="flex cursor-pointer list-none items-center gap-2 px-1 py-2.5 [&::-webkit-details-marker]:hidden">
                          {title}
                          <ChevronDown size={16} className="shrink-0 text-muted group-open:rotate-180" aria-hidden="true" />
                        </summary>
                        <div className="space-y-2 pb-3 pl-[4.5rem] pr-1 text-sm">
                          {w.details && <p className="whitespace-pre-line">{w.details}</p>}
                          {w.objectives && (
                            <p className="whitespace-pre-line text-muted">
                              <strong>Objectives:</strong> {w.objectives}
                            </p>
                          )}
                        </div>
                      </details>
                    ) : (
                      <div className="flex items-center gap-2 py-2.5 pl-1 pr-7">{title}</div>
                    )}
                  </li>
                )
              })}
            </ol>
          )}
        </div>
      </div>
    </dialog>
  )
}
