import { useEffect, useRef } from 'react'
import { ChevronDown, X } from 'lucide-react'
import { naira } from '../lib/money'

const day = (v) => new Date(v).toLocaleDateString('en-NG', { day: 'numeric', month: 'short', year: 'numeric' })

// The student's own invoices and receipts, in the same style of pop-up as the scheme of work.
export default function FeesModal({ fees, onClose }) {
  const ref = useRef(null)

  useEffect(() => {
    if (!ref.current.open) ref.current.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = ''
    }
  }, [])

  const owing = Number(fees.owing)

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current.close()}
      aria-labelledby="fees-title"
      className="m-0 mt-auto max-h-[85dvh] w-full max-w-full overflow-hidden rounded-t-2xl bg-surface p-0 text-ink backdrop:bg-black/50 sm:m-auto sm:max-w-lg sm:rounded-2xl"
    >
      <div className="flex max-h-[85dvh] flex-col">
        <header className="flex items-start justify-between gap-3 bg-board px-5 py-4 text-chalk">
          <div>
            <h2 id="fees-title" className="text-xl font-bold">My school fees</h2>
            <p className="text-sm text-chalk-muted">{owing > 0 ? `${naira(owing)} still to pay` : 'Nothing to pay'}</p>
          </div>
          <button type="button" onClick={() => ref.current.close()} aria-label="Close" className="rounded-lg p-1">
            <X size={22} aria-hidden="true" />
          </button>
        </header>

        <div className="overflow-y-auto px-5 py-4">
          <h3 className="font-bold">Invoices</h3>
          {fees.invoices.length === 0 ? (
            <p className="mt-1 text-muted">No invoice has been raised for you yet.</p>
          ) : (
            <ul className="mt-2 divide-y divide-rule border-y border-rule">
              {fees.invoices.map((i) => {
                const balance = Number(i.balance)
                return (
                  <li key={i.id}>
                    <details className="group">
                      <summary className="flex cursor-pointer list-none items-center gap-2 py-2.5 [&::-webkit-details-marker]:hidden">
                        <span className="min-w-0 flex-1">
                          <span className="block font-semibold">{i.term}</span>
                          <span className="block text-sm text-muted">{i.number}</span>
                        </span>
                        <span
                          className={`shrink-0 rounded-full px-2.5 py-0.5 text-sm font-bold ${balance > 0 ? 'bg-mark text-mark-ink' : 'bg-ok/15 text-ok'}`}
                        >
                          {balance > 0 ? `${naira(balance)} owing` : 'Paid'}
                        </span>
                        <ChevronDown size={16} className="shrink-0 text-muted group-open:rotate-180" aria-hidden="true" />
                      </summary>
                      <dl className="pb-3 text-sm">
                        {i.items.map((item, n) => (
                          <div key={n} className="flex justify-between gap-3">
                            <dt>{item.name}</dt>
                            <dd className="tnum">{naira(item.amount)}</dd>
                          </div>
                        ))}
                        <div className="mt-1 flex justify-between border-t border-rule pt-1 font-bold">
                          <dt>Total</dt>
                          <dd className="tnum">{naira(i.total)}</dd>
                        </div>
                        <div className="flex justify-between">
                          <dt>Paid</dt>
                          <dd className="tnum">{naira(i.paid)}</dd>
                        </div>
                        {i.due && balance > 0 && <p className="mt-1 text-muted">Due {day(i.due)}</p>}
                      </dl>
                    </details>
                  </li>
                )
              })}
            </ul>
          )}

          <h3 className="mt-5 font-bold">Receipts</h3>
          {fees.receipts.length === 0 ? (
            <p className="mt-1 text-muted">No payment has been recorded yet.</p>
          ) : (
            <ul className="mt-2 divide-y divide-rule border-y border-rule">
              {fees.receipts.map((r) => (
                <li key={r.id} className="py-2.5">
                  <span className="block">
                    <span className="block font-semibold">{naira(r.amount)}</span>
                    <span className="block text-sm text-muted">
                      {day(r.date)} · {r.method} · {r.number}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </dialog>
  )
}
