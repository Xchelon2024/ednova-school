import { useCallback, useEffect, useState } from 'react'

function getCsrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

async function apiRequest(url, options = {}) {
  const headers = {
    'X-Requested-With': 'XMLHttpRequest',
    ...(options.headers || {}),
  }
  const method = (options.method || 'GET').toUpperCase()
  if (method !== 'GET' && method !== 'HEAD') {
    headers['Content-Type'] = 'application/json'
    headers['X-CSRFToken'] = getCsrfToken()
  }
  const res = await fetch(url, {
    credentials: 'same-origin',
    ...options,
    method,
    headers,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`)
  }
  return data
}

function StatusBadge({ status, label }) {
  const styles = {
    paid: 'bg-emerald-100 text-emerald-800',
    partial: 'bg-amber-100 text-amber-800',
    unpaid: 'bg-red-100 text-red-800',
  }
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
        styles[status] || 'bg-slate-100 text-slate-700'
      }`}
    >
      {label || status}
    </span>
  )
}

/* ---------- Finance charts (pure SVG/CSS, no extra packages) ---------- */

// Status colours (checked for colour-blind separation). Always shown with a text label too.
const STATUS_META = {
  paid: { label: 'Paid', color: '#059669', icon: '✓' },
  partial: { label: 'Part paid', color: '#ca8a04', icon: '½' },
  unpaid: { label: 'Unpaid', color: '#b91c1c', icon: '!' },
}
const COLLECTED_COLOR = '#059669'
const REMAINING_COLOR = '#e2e8f0'

// Accepts 1500, "1500.00" or "1,500.00" and returns a number.
function num(v) {
  if (typeof v === 'number') return Number.isFinite(v) ? v : 0
  const n = parseFloat(String(v ?? '').replace(/[^0-9.-]/g, ''))
  return Number.isFinite(n) ? n : 0
}

const naira = (n) => '₦' + Math.round(n).toLocaleString('en-NG')

function nairaShort(n) {
  if (n >= 1e6) return '₦' + (n / 1e6).toFixed(n >= 1e7 ? 0 : 1).replace(/\.0$/, '') + 'M'
  if (n >= 1e3) return '₦' + Math.round(n / 1e3) + 'K'
  return '₦' + Math.round(n)
}

// Works out Paid / Partially Paid / Unpaid from the amounts, so the badge is right
// even if the server's stored "status" has not been refreshed after a payment.
function invoiceStatus(inv) {
  const total = num(inv.total_amount)
  const paid = num(inv.amount_paid)
  const balance = inv.balance !== undefined ? num(inv.balance) : Math.max(total - paid, 0)
  if (total > 0 && balance <= 0) return 'paid'
  if (paid > 0) return 'partial'
  return 'unpaid'
}

const STATUS_LABELS = { paid: 'Paid', partial: 'Partially Paid', unpaid: 'Unpaid' }

function fmtDate(v) {
  if (!v) return '—'
  const d = new Date(v)
  return Number.isNaN(d.getTime())
    ? String(v)
    : d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}

function buildFinanceStats(invoices) {
  const counts = { paid: 0, partial: 0, unpaid: 0 }
  const arms = new Map()
  const owing = []

  for (const inv of invoices) {
    const total = num(inv.total_amount)
    const paid = num(inv.amount_paid)
    const balance = inv.balance !== undefined ? num(inv.balance) : Math.max(total - paid, 0)
    const status = invoiceStatus(inv)
    counts[status] += 1

    const label = inv.class_arm_name || inv.class_name || 'No class'
    const arm = arms.get(label) || { label, billed: 0, collected: 0, count: 0 }
    arm.billed += total
    arm.collected += paid
    arm.count += 1
    arms.set(label, arm)

    if (balance > 0) owing.push({ inv, balance })
  }

  const armList = Array.from(arms.values())
    .map((a) => ({
      ...a,
      outstanding: Math.max(a.billed - a.collected, 0),
      rate: a.billed ? (a.collected / a.billed) * 100 : 0,
    }))
    .sort((a, b) => b.outstanding - a.outstanding)

  owing.sort((a, b) => b.balance - a.balance)

  return { counts, total: invoices.length, armList, owing: owing.slice(0, 5) }
}

const PAGE_SIZES = [20, 50, 100]

function Pagination({ view, size, onPage, onSize }) {
  if (view.count <= PAGE_SIZES[0]) return null
  const button =
    'rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40'
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center justify-between gap-3 pt-3 text-xs text-slate-600">
      <span aria-live="polite">
        Showing <strong>{view.from}–{view.to}</strong> of <strong>{view.count}</strong>
      </span>
      <label className="flex items-center gap-2">
        Per page
        <select
          value={size}
          onChange={(e) => onSize(Number(e.target.value))}
          className="rounded-lg border border-slate-300 bg-white px-2 py-1.5"
        >
          {PAGE_SIZES.map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
      </label>
      <div className="flex items-center gap-2">
        <button type="button" className={button} disabled={view.page === 1} onClick={() => onPage(1)}>
          First
        </button>
        <button type="button" className={button} disabled={view.page === 1} onClick={() => onPage(view.page - 1)}>
          Previous
        </button>
        <span>
          Page {view.page} of {view.pages}
        </span>
        <button type="button" className={button} disabled={view.page === view.pages} onClick={() => onPage(view.page + 1)}>
          Next
        </button>
        <button type="button" className={button} disabled={view.page === view.pages} onClick={() => onPage(view.pages)}>
          Last
        </button>
      </div>
    </nav>
  )
}

function ChartCard({ title, hint, children, className = '' }) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
      <div className="mt-4">{children}</div>
    </div>
  )
}

function CollectionRing({ collected, billed, rate }) {
  const size = 148
  const stroke = 16
  const r = (size - stroke) / 2
  const circ = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, rate))
  const filled = (pct / 100) * circ
  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-center">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        role="img"
        aria-label={`${pct.toFixed(0)} percent of billed fees collected`}
        className="shrink-0"
      >
        <title>{`${naira(collected)} collected of ${naira(billed)} billed`}</title>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={REMAINING_COLOR} strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={COLLECTED_COLOR}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${filled} ${circ - filled}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
        <text x="50%" y="48%" textAnchor="middle" className="fill-slate-900" fontSize="28" fontWeight="700">
          {pct.toFixed(0)}%
        </text>
        <text x="50%" y="63%" textAnchor="middle" className="fill-slate-500" fontSize="11">
          collected
        </text>
      </svg>
      <dl className="w-full space-y-2 text-sm">
        <div className="flex items-center gap-2">
          <span className="h-3 w-3 rounded-sm" style={{ background: COLLECTED_COLOR }} />
          <dt className="text-slate-600">Collected</dt>
          <dd className="ml-auto font-semibold text-slate-900">{naira(collected)}</dd>
        </div>
        <div className="flex items-center gap-2">
          <span className="h-3 w-3 rounded-sm" style={{ background: REMAINING_COLOR }} />
          <dt className="text-slate-600">Still owed</dt>
          <dd className="ml-auto font-semibold text-slate-900">{naira(Math.max(billed - collected, 0))}</dd>
        </div>
      </dl>
    </div>
  )
}

function StatusBreakdown({ counts, total }) {
  const keys = ['paid', 'partial', 'unpaid']
  return (
    <div>
      <div
        className="flex h-5 w-full gap-0.5 overflow-hidden rounded-md bg-slate-100"
        role="img"
        aria-label={keys.map((k) => `${counts[k]} ${STATUS_META[k].label}`).join(', ')}
      >
        {keys.map(
          (k) =>
            counts[k] > 0 && (
              <div
                key={k}
                title={`${STATUS_META[k].label}: ${counts[k]} of ${total} invoices`}
                style={{ width: `${(counts[k] / total) * 100}%`, background: STATUS_META[k].color }}
              />
            )
        )}
      </div>
      <ul className="mt-4 space-y-2 text-sm">
        {keys.map((k) => (
          <li key={k} className="flex items-center gap-2">
            <span
              className="flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-bold text-white"
              style={{ background: STATUS_META[k].color }}
              aria-hidden="true"
            >
              {STATUS_META[k].icon}
            </span>
            <span className="text-slate-700">{STATUS_META[k].label}</span>
            <span className="ml-auto font-semibold text-slate-900">{counts[k]}</span>
            <span className="w-12 text-right text-xs text-slate-500">
              {total ? Math.round((counts[k] / total) * 100) : 0}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function ClassBars({ arms }) {
  const maxBilled = Math.max(...arms.map((a) => a.billed), 1)
  return (
    <div className="space-y-3">
      {arms.map((a) => (
        <div
          key={a.label}
          title={`${a.label}: ${naira(a.collected)} collected of ${naira(a.billed)} (${a.rate.toFixed(0)}%) · ${a.count} invoices`}
        >
          <div className="flex items-baseline justify-between gap-3 text-xs">
            <span className="font-medium text-slate-800">{a.label}</span>
            <span className="text-slate-500">
              <span className="font-semibold text-slate-900">{nairaShort(a.collected)}</span> of{' '}
              {nairaShort(a.billed)} · {a.rate.toFixed(0)}%
            </span>
          </div>
          <div className="mt-1 h-3 rounded-full bg-slate-100" style={{ width: `${(a.billed / maxBilled) * 100}%`, minWidth: '4rem' }}>
            <div
              className="h-full rounded-full"
              style={{ width: `${Math.min(a.rate, 100)}%`, background: COLLECTED_COLOR }}
            />
          </div>
        </div>
      ))}
    </div>
  )
}

export default function FinancePage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [selectedTermId, setSelectedTermId] = useState('')
  const [tab, setTab] = useState('invoices') // 'invoices' | 'receipts' | 'overview' | 'fees' | 'access'
  const [popup, setPopup] = useState(null)

  // Invoice filters & slide-in payment drawer
  const [invArmId, setInvArmId] = useState('')
  const [invStatus, setInvStatus] = useState('')
  const [invSearch, setInvSearch] = useState('')
  const [drawerInvoice, setDrawerInvoice] = useState(null)
  const [drawerOpen, setDrawerOpen] = useState(false)

  // Fee structure form
  const [feeName, setFeeName] = useState('')
  const [feeTermId, setFeeTermId] = useState('')
  const [feeClassId, setFeeClassId] = useState('')
  const [feeItems, setFeeItems] = useState([{ name: '', amount: '' }])

  // Payment & Additional Charge forms
  const [payAmount, setPayAmount] = useState('')
  const [payMethod, setPayMethod] = useState('bank')
  const [payRef, setPayRef] = useState('')
  const [chargeName, setChargeName] = useState('')
  const [chargeAmount, setChargeAmount] = useState('')

  const [receiptsData, setReceiptsData] = useState({ receipts: [], total_amount: '0.00' })
  const [receiptsLoading, setReceiptsLoading] = useState(false)
  const [rcpMethod, setRcpMethod] = useState('')
  const [rcpSearch, setRcpSearch] = useState('')
  const [drawerReceipt, setDrawerReceipt] = useState(null)
  const [receiptDrawerOpen, setReceiptDrawerOpen] = useState(false)
  const [sendingEmailId, setSendingEmailId] = useState(null)


  // Result access control state
  const [reasonMap, setReasonMap] = useState({})
  const [accessSearch, setAccessSearch] = useState('')

  // Pagination: the page each list is on, and how many rows a page holds.
  const [pageSize, setPageSize] = useState(PAGE_SIZES[0])
  const [pages, setPages] = useState({})

  const loadOverview = useCallback(
    async (termOverride = null) => {
      setLoading(true)
      try {
        const termVal = termOverride !== null ? termOverride : selectedTermId
        const qs = termVal ? `?term=${encodeURIComponent(termVal)}` : ''
        const res = await apiRequest(`/api/finance/${qs}`)
        setData(res)
        if (res.selected_term_id && !termVal) {
          setSelectedTermId(String(res.selected_term_id))
        }
        if (res.terms?.length) {
          setFeeTermId((prev) => prev || String(res.selected_term_id || res.terms[0].id))
        }
        if (res.classes?.length) {
          setFeeClassId((prev) => prev || String(res.classes[0].id))
        }
        if (res.payment_methods?.length) {
          setPayMethod((prev) => prev || res.payment_methods[0].value)
        }
      } catch (err) {
        setPopup({ type: 'error', title: 'Action Failed', message: err.message })
      } finally {
        setLoading(false)
      }
    },
    [selectedTermId]
  )

  useEffect(() => {
    loadOverview('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const loadReceipts = useCallback(async () => {
    setReceiptsLoading(true)
    try {
      const params = new URLSearchParams()
      if (selectedTermId) params.set('term', selectedTermId)
      if (rcpMethod) params.set('method', rcpMethod)
      if (rcpSearch.trim()) params.set('q', rcpSearch.trim())
      const qs = params.toString() ? `?${params.toString()}` : ''
      const res = await apiRequest(`/api/finance/receipts/${qs}`)
      setReceiptsData({
        receipts: res.receipts || [],
        total_amount: res.total_amount || '0.00',
      })
    } catch (err) {
      setPopup({ type: 'error', title: 'Receipts Error', message: err.message })
    } finally {
      setReceiptsLoading(false)
    }
  }, [selectedTermId, rcpMethod, rcpSearch])

  // Reload when the Receipts tab opens or a filter changes (search waits 300 ms after typing stops).
  useEffect(() => {
    if (tab !== 'receipts') return undefined
    const timer = setTimeout(loadReceipts, rcpSearch ? 300 : 0)
    return () => clearTimeout(timer)
  }, [tab, loadReceipts, rcpSearch])

  async function openPaymentDrawer(inv) {
    setDrawerInvoice(inv)
    setPayAmount(inv.balance)
    setPayRef('')
    setChargeName('')
    setChargeAmount('')
    setDrawerOpen(true)
    try {
      const res = await apiRequest(`/api/finance/invoice/${inv.id}/`)
      setDrawerInvoice(res.invoice)
      setPayAmount(res.invoice.balance)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  function closePaymentDrawer() {
    setDrawerOpen(false)
    setTimeout(() => setDrawerInvoice(null), 200)
  }

  async function handleCreateFeeStructure(e) {
    e.preventDefault()
    try {
      const res = await apiRequest('/api/finance/fees/', {
        method: 'POST',
        body: JSON.stringify({
          name: feeName,
          academic_term_id: Number(feeTermId),
          academic_class_id: Number(feeClassId),
          items: feeItems.filter((i) => i.name.trim() && i.amount !== ''),
        }),
      })
      setFeeName('')
      setFeeItems([{ name: '', amount: '' }])
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadOverview()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleGenerateInvoices(feeStructureId) {
    try {
      const res = await apiRequest(`/api/finance/fees/${feeStructureId}/generate/`, {
        method: 'POST',
      })
      setPopup({ type: 'success', title: 'Invoices Generated', message: res.message })
      await loadOverview()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleRecordPayment(e) {
    e.preventDefault()
    if (!drawerInvoice) return
    try {
      const res = await apiRequest(`/api/finance/invoice/${drawerInvoice.id}/payment/`, {
        method: 'POST',
        body: JSON.stringify({
          amount: payAmount,
          method: payMethod,
          reference: payRef,
        }),
      })
      setDrawerInvoice(res.invoice)
      setPayAmount(res.invoice.balance)
      setPayRef('')
      setPopup({
        type: 'success',
        title: 'Payment Recorded',
        message: `${res.message} Receipt: ${res.receipt_number || 'Generated'}`,
      })
      await loadOverview()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleAddCharge(e) {
    e.preventDefault()
    if (!drawerInvoice) return
    try {
      const res = await apiRequest(`/api/finance/invoice/${drawerInvoice.id}/add-charge/`, {
        method: 'POST',
        body: JSON.stringify({
          name: chargeName,
          amount: chargeAmount,
        }),
      })
      setDrawerInvoice(res.invoice)
      setPayAmount(res.invoice.balance)
      setChargeName('')
      setChargeAmount('')
      setPopup({ type: 'success', title: 'Charge Added', message: res.message })
      await loadOverview()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleAccessAction(studentId, action) {
    try {
      const res = await apiRequest(`/api/finance/students/${studentId}/result-access/`, {
        method: 'POST',
        body: JSON.stringify({
          action,
          reason: reasonMap[studentId] || '',
        }),
      })
      setPopup({ type: 'success', title: 'Updated', message: res.message })
      await loadOverview()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleSendReceiptEmail(rcp) {
    setSendingEmailId(rcp.id)
    try {
      const res = await apiRequest(`/api/finance/receipts/${rcp.id}/send-email/`, {
        method: 'POST',
      })
      setPopup({ type: 'success', title: 'Email Sent', message: res.message })
    } catch (err) {
      setPopup({ type: 'error', title: 'Email Failed', message: err.message })
    } finally {
      setSendingEmailId(null)
    }
  }

  function openReceiptDrawer(rcp) {
    setDrawerReceipt(rcp)
    setReceiptDrawerOpen(true)
  }

  function closeReceiptDrawer() {
    setReceiptDrawerOpen(false)
    setTimeout(() => setDrawerReceipt(null), 200)
  }

  if (loading && !data) {
    return <div className="p-6 text-sm text-slate-500">Loading finance...</div>
  }

  const canManage = Boolean(data?.can_manage_finance)
  const summary = data?.summary || {}
  const stats = buildFinanceStats(data?.invoices || [])
  const billedTotal = num(summary.total_billed)
  const collectedTotal = num(summary.total_collected)
  const rateTotal = summary.collection_rate !== undefined
    ? num(summary.collection_rate)
    : billedTotal ? (collectedTotal / billedTotal) * 100 : 0

  // Build unique class arm options from invoices if backend doesn't return class_arms separately
  const armOptions = (() => {
    if (data?.class_arms?.length) return data.class_arms
    const map = new Map()
    for (const inv of data?.invoices || []) {
      const key = inv.class_arm_id || inv.class_arm_name || inv.class_name
      if (key && !map.has(String(key))) {
        map.set(String(key), {
          id: inv.class_arm_id || key,
          label: inv.class_arm_name || inv.class_name,
        })
      }
    }
    return Array.from(map.values())
  })()

  const filteredInvoices = (data?.invoices || []).filter((inv) => {
    if (invArmId) {
      const armKey = String(inv.class_arm_id || inv.class_arm_name || inv.class_name || '')
      if (armKey !== invArmId) return false
    }
    if (invStatus && invoiceStatus(inv) !== invStatus) return false
    if (invSearch.trim()) {
      const q = invSearch.trim().toLowerCase()
      const hay = `${inv.invoice_number} ${inv.student_name} ${inv.registration_number}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })

  const filteredStudents = (data?.students || []).filter((st) =>
    `${st.name} ${st.registration_number} ${st.class_label}`.toLowerCase().includes(accessSearch.trim().toLowerCase())
  )

  // A list goes back to page 1 whenever its filters (the key) change.
  function paginate(name, list, ...filters) {
    const key = JSON.stringify([selectedTermId, pageSize, ...filters])
    const count = list.length
    const total = Math.max(1, Math.ceil(count / pageSize))
    const page = Math.min(pages[name]?.key === key ? pages[name].page : 1, total)
    const start = (page - 1) * pageSize
    return {
      rows: list.slice(start, start + pageSize),
      page,
      pages: total,
      count,
      from: count ? start + 1 : 0,
      to: Math.min(start + pageSize, count),
      go: (next) => setPages((p) => ({ ...p, [name]: { key, page: next } })),
    }
  }

  const invoicePage = paginate('invoices', filteredInvoices, invArmId, invStatus, invSearch)
  const receiptPage = paginate('receipts', receiptsData.receipts, rcpMethod, rcpSearch)
  const accessPage = paginate('access', filteredStudents, accessSearch)

  return (
    <div className="relative space-y-6 p-4 md:p-6">
      {popup && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-md rounded-xl border bg-white p-6 shadow-xl">
            <h3
              className={`text-lg font-semibold ${
                popup.type === 'error' ? 'text-red-600' : 'text-emerald-700'
              }`}
            >
              {popup.title}
            </h3>
            <p className="mt-2 text-sm text-gray-700">{popup.message}</p>
            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setPopup(null)}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
              >
                OK
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Slide-in Payment Drawer over semi-transparent backdrop */}
      {drawerOpen && drawerInvoice && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/40">
          <div
            className="fixed inset-0"
            onClick={closePaymentDrawer}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex h-full w-full max-w-lg flex-col justify-between overflow-y-auto bg-white p-6 shadow-2xl transition-transform duration-200">
            <div className="space-y-5">
              <div className="flex items-start justify-between border-b border-slate-200 pb-4">
                <div>
                  <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
                    Record Payment · {drawerInvoice.invoice_number}
                  </div>
                  <h2 className="mt-1 text-xl font-bold text-slate-900">
                    {drawerInvoice.student_name}
                  </h2>
                  <p className="text-xs text-slate-600">
                    {drawerInvoice.registration_number && `${drawerInvoice.registration_number} · `}
                    {drawerInvoice.class_arm_name || drawerInvoice.class_name} ·{' '}
                    {drawerInvoice.term_name}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={closePaymentDrawer}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  Close
                </button>
              </div>

              <div className="grid grid-cols-3 gap-3 rounded-xl bg-slate-50 p-3.5 text-sm">
                <div>
                  <div className="text-xs text-slate-500">Amount</div>
                  <div className="font-bold text-slate-900">{drawerInvoice.total_amount}</div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">Paid Amt</div>
                  <div className="font-bold text-emerald-700">{drawerInvoice.amount_paid}</div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">Balance</div>
                  <div className="font-bold text-red-600">{drawerInvoice.balance}</div>
                </div>
              </div>

              {canManage && Number(drawerInvoice.balance) > 0 && (
                <form onSubmit={handleRecordPayment} className="space-y-3 rounded-xl border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">Payment Details</h3>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">Amount</label>
                    <input
                      type="number"
                      step="0.01"
                      required
                      value={payAmount}
                      onChange={(e) => setPayAmount(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">Method</label>
                    <select
                      value={payMethod}
                      onChange={(e) => setPayMethod(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    >
                      {data?.payment_methods?.map((pm) => (
                        <option key={pm.value} value={pm.value}>
                          {pm.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      Reference (optional)
                    </label>
                    <input
                      type="text"
                      value={payRef}
                      onChange={(e) => setPayRef(e.target.value)}
                      placeholder="Teller / transfer reference"
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <button
                    type="submit"
                    className="w-full rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"
                  >
                    Save Payment & Issue Receipt
                  </button>
                </form>
              )}

              {canManage && (
                <form onSubmit={handleAddCharge} className="space-y-2 rounded-xl border border-slate-200 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                    Add Additional Charge
                  </h3>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      required
                      value={chargeName}
                      onChange={(e) => setChargeName(e.target.value)}
                      placeholder="Charge name"
                      className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <input
                      type="number"
                      step="0.01"
                      required
                      value={chargeAmount}
                      onChange={(e) => setChargeAmount(e.target.value)}
                      placeholder="Amount"
                      className="w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <button
                      type="submit"
                      className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      Add
                    </button>
                  </div>
                </form>
              )}

              {(drawerInvoice.items || []).length > 0 && (
                <div className="space-y-1.5 text-xs">
                  <div className="font-semibold text-slate-700">Invoice Items</div>
                  {drawerInvoice.items.map((it) => (
                    <div key={it.id} className="flex justify-between border-b border-slate-100 py-1">
                      <span className="text-slate-700">
                        {it.name} ({it.category_display})
                      </span>
                      <span className="font-medium text-slate-900">{it.amount}</span>
                    </div>
                  ))}
                </div>
              )}

              {(drawerInvoice.payments || []).length > 0 && (
                <div className="space-y-1.5 text-xs">
                  <div className="font-semibold text-slate-700">Payment History</div>
                  {drawerInvoice.payments.map((p) => (
                    <div key={p.id} className="flex justify-between border-b border-slate-100 py-1">
                      <span className="text-slate-600">
                        {p.receipt_number || `#${p.id}`} · {p.method_display}
                      </span>
                      <span className="font-semibold text-emerald-700">{p.amount}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </aside>
        </div>
      )}

      {/* Receipt details drawer */}
      {receiptDrawerOpen && drawerReceipt && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/40">
          <div className="fixed inset-0" onClick={closeReceiptDrawer} aria-hidden="true" />
          <aside className="relative z-10 h-full w-full max-w-md overflow-y-auto bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between border-b border-slate-200 pb-4">
              <div>
                <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Receipt
                </div>
                <h2 className="mt-1 text-xl font-bold text-slate-900">
                  {drawerReceipt.receipt_number || `#${drawerReceipt.id}`}
                </h2>
              </div>
              <button
                type="button"
                onClick={closeReceiptDrawer}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Close
              </button>
            </div>

            <dl className="mt-4 space-y-3 text-sm">
              {[
                ['Student', drawerReceipt.student_name],
                ['Admission No.', drawerReceipt.registration_number],
                ['Class', drawerReceipt.class_arm_name || drawerReceipt.class_name || drawerReceipt.class_label],
                ['Invoice', drawerReceipt.invoice_number],
                ['Date', fmtDate(drawerReceipt.paid_at || drawerReceipt.date || drawerReceipt.created_at)],
                ['Method', drawerReceipt.method_display || drawerReceipt.method],
                ['Reference', drawerReceipt.reference],
                ['Received by', drawerReceipt.received_by || drawerReceipt.recorded_by],
              ]
                .filter(([, v]) => v)
                .map(([label, value]) => (
                  <div key={label} className="flex justify-between gap-4 border-b border-slate-100 pb-2">
                    <dt className="text-slate-500">{label}</dt>
                    <dd className="text-right font-medium text-slate-900">{value}</dd>
                  </div>
                ))}
              <div className="flex justify-between gap-4 rounded-lg bg-emerald-50 p-3">
                <dt className="font-medium text-emerald-800">Amount paid</dt>
                <dd className="text-lg font-bold text-emerald-800">{drawerReceipt.amount}</dd>
              </div>
            </dl>

            <div className="mt-6 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => window.print()}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Print
              </button>
              {canManage && (
                <button
                  type="button"
                  disabled={sendingEmailId === drawerReceipt.id}
                  onClick={() => handleSendReceiptEmail(drawerReceipt)}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {sendingEmailId === drawerReceipt.id ? 'Sending...' : 'Send by email'}
                </button>
              )}
            </div>
          </aside>
        </div>
      )}

      {/* Header & Term Selector */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Finance</h1>
          <p className="text-sm text-slate-600">
            Session: <strong>{data?.academic_session?.name}</strong>
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-xs font-medium text-slate-700">Term:</label>
          <select
            value={selectedTermId}
            onChange={(e) => {
              const val = e.target.value
              setSelectedTermId(val)
              loadOverview(val)
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            {data?.terms?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { id: 'invoices', label: 'Invoices' },
          { id: 'receipts', label: 'Receipts' },
          { id: 'overview', label: 'Summary' },
          { id: 'fees', label: 'Fee Structures' },
          { id: 'access', label: 'Result Access Control' },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              tab === t.id
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: FULL-WIDTH INVOICES LIST WITH CLASS ARM FILTER */}
      {tab === 'invoices' && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <select
              value={invArmId}
              onChange={(e) => setInvArmId(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All Class Arms</option>
              {armOptions.map((arm) => (
                <option key={arm.id} value={String(arm.id)}>
                  {arm.label}
                </option>
              ))}
            </select>

            <select
              value={invStatus}
              onChange={(e) => setInvStatus(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All Statuses</option>
              <option value="paid">Paid</option>
              <option value="partial">Partially Paid</option>
              <option value="unpaid">Unpaid</option>
            </select>

            <input
              type="text"
              value={invSearch}
              onChange={(e) => setInvSearch(e.target.value)}
              placeholder="Search student, reg #, invoice #..."
              className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-700">Student</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-700">Class Arm</th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-700">Amount</th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-700">Paid Amt</th>
                  <th className="px-3 py-2.5 text-center font-semibold text-slate-700">Status</th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-700">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredInvoices.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-3 py-6 text-center text-slate-500">
                      No invoices match the selected filters.
                    </td>
                  </tr>
                ) : (
                  invoicePage.rows.map((inv) => (
                    <tr key={inv.id} className="hover:bg-slate-50">
                      <td className="px-3 py-2.5">
                        <div className="font-medium text-slate-900">{inv.student_name}</div>
                        <div className="text-xs text-slate-500">
                          {inv.invoice_number}
                          {inv.registration_number ? ` · ${inv.registration_number}` : ''}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 text-slate-700">
                        {inv.class_arm_name || inv.class_name}
                      </td>
                      <td className="px-3 py-2.5 text-right font-medium text-slate-900">
                        {inv.total_amount}
                      </td>
                      <td className="px-3 py-2.5 text-right font-medium text-emerald-700">
                        {inv.amount_paid}
                      </td>
                      <td className="px-3 py-2.5 text-center">
                        <StatusBadge status={invoiceStatus(inv)} label={STATUS_LABELS[invoiceStatus(inv)]} />
                      </td>
                      <td className="px-3 py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => openPaymentDrawer(inv)}
                          className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                        >
                          Record Payment
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          <Pagination view={invoicePage} size={pageSize} onPage={invoicePage.go} onSize={setPageSize} />
        </div>
      )}

      {/* RECEIPTS TAB */}
      {tab === 'receipts' && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <select
              value={rcpMethod}
              onChange={(e) => setRcpMethod(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Methods</option>
              {data?.payment_methods?.map((pm) => (
                <option key={pm.value} value={pm.value}>
                  {pm.label}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={rcpSearch}
              onChange={(e) => setRcpSearch(e.target.value)}
              placeholder="Search student, receipt no., reference..."
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
            />
            <div className="rounded-lg bg-emerald-50 px-3 py-2 text-right">
              <div className="text-[11px] text-emerald-700">Total received</div>
              <div className="text-base font-bold text-emerald-800">{receiptsData.total_amount}</div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-700">Receipt</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-700">Student</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-700">Date</th>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-700">Method</th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-700">Amount</th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-700">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {receiptsLoading && receiptsData.receipts.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-3 py-6 text-center text-slate-500">
                      Loading receipts...
                    </td>
                  </tr>
                ) : receiptsData.receipts.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-3 py-6 text-center text-slate-500">
                      No receipts match the selected filters.
                    </td>
                  </tr>
                ) : (
                  receiptPage.rows.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50">
                      <td className="px-3 py-2.5 font-mono text-xs text-slate-700">
                        {r.receipt_number || `#${r.id}`}
                      </td>
                      <td className="px-3 py-2.5">
                        <div className="font-medium text-slate-900">{r.student_name}</div>
                        <div className="text-xs text-slate-500">
                          {r.class_arm_name || r.class_name || r.class_label}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 text-slate-600">
                        {fmtDate(r.paid_at || r.date || r.created_at)}
                      </td>
                      <td className="px-3 py-2.5 text-slate-600">{r.method_display || r.method}</td>
                      <td className="px-3 py-2.5 text-right font-semibold text-emerald-700">
                        {r.amount}
                      </td>
                      <td className="space-x-2 px-3 py-2.5 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => openReceiptDrawer(r)}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          View
                        </button>
                        {canManage && (
                          <button
                            type="button"
                            disabled={sendingEmailId === r.id}
                            onClick={() => handleSendReceiptEmail(r)}
                            className="rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                          >
                            {sendingEmailId === r.id ? 'Sending...' : 'Email'}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          <Pagination view={receiptPage} size={pageSize} onPage={receiptPage.go} onSize={setPageSize} />
        </div>
      )}

      {/* TAB 2: SUMMARY */}
      {tab === 'overview' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Total Billed</div>
              <div className="mt-1 text-xl font-bold text-slate-900">{summary.total_billed}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Total Collected</div>
              <div className="mt-1 text-xl font-bold text-emerald-700">
                {summary.total_collected}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Outstanding Balance</div>
              <div className="mt-1 text-xl font-bold text-red-600">{summary.outstanding}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Collection Rate</div>
              <div className="mt-1 text-xl font-bold text-slate-900">
                {summary.collection_rate}%
              </div>
            </div>
          </div>

          {stats.total === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
              No invoices for this term yet. Create a fee structure, then press
              <strong> Generate Invoices</strong> to see charts here.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                <ChartCard title="Fees collected" hint="Share of the billed amount that has been paid">
                  <CollectionRing collected={collectedTotal} billed={billedTotal} rate={rateTotal} />
                </ChartCard>

                <ChartCard title="Invoices by status" hint={`${stats.total} invoices this term`}>
                  <StatusBreakdown counts={stats.counts} total={stats.total} />
                </ChartCard>

                <ChartCard title="Biggest balances" hint={canManage ? "Click a name to record a payment" : "Students owing the most"}>
                  {stats.owing.length === 0 ? (
                    <p className="text-sm text-emerald-700">Everyone has paid in full.</p>
                  ) : (
                    <ul className="divide-y divide-slate-100">
                      {stats.owing.map(({ inv, balance }) => (
                        <li key={inv.id} className="flex items-center justify-between gap-3 py-2">
                          <button
                            type="button"
                            onClick={() => canManage && openPaymentDrawer(inv)}
                            className={`min-w-0 text-left ${canManage ? 'hover:underline' : 'cursor-default'}`}
                          >
                            <div className="truncate text-sm font-medium text-slate-900">
                              {inv.student_name}
                            </div>
                            <div className="truncate text-xs text-slate-500">
                              {inv.class_arm_name || inv.class_name}
                            </div>
                          </button>
                          <span className="shrink-0 text-sm font-semibold text-red-700">
                            {naira(balance)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </ChartCard>
              </div>

              <ChartCard
                title="Collection by class"
                hint="Bar length is the amount billed, green is what has been paid. Classes owing the most are first."
              >
                <ClassBars arms={stats.armList} />
              </ChartCard>
            </>
          )}
        </div>
      )}

      {/* TAB 3: FEE STRUCTURES */}
      {tab === 'fees' && (
        <div className="space-y-6">
          {canManage && (
            <form
              onSubmit={handleCreateFeeStructure}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
            >
              <h2 className="text-base font-semibold text-slate-900">Create Fee Structure</h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <input
                  type="text"
                  required
                  value={feeName}
                  onChange={(e) => setFeeName(e.target.value)}
                  placeholder="e.g. First Term School Fees"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <select
                  value={feeTermId}
                  onChange={(e) => setFeeTermId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {data?.terms?.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
                <select
                  value={feeClassId}
                  onChange={(e) => setFeeClassId(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {data?.classes?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-medium text-slate-700">Fee Items</div>
                {feeItems.map((it, idx) => (
                  <div key={idx} className="flex gap-2">
                    <input
                      type="text"
                      value={it.name}
                      onChange={(e) => {
                        const next = [...feeItems]
                        next[idx] = { ...next[idx], name: e.target.value }
                        setFeeItems(next)
                      }}
                      placeholder="Item name (e.g. Tuition)"
                      className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    <input
                      type="number"
                      step="0.01"
                      value={it.amount}
                      onChange={(e) => {
                        const next = [...feeItems]
                        next[idx] = { ...next[idx], amount: e.target.value }
                        setFeeItems(next)
                      }}
                      placeholder="Amount"
                      className="w-40 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setFeeItems([...feeItems, { name: '', amount: '' }])}
                  className="rounded border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700"
                >
                  + Add Line Item
                </button>
              </div>

              <button
                type="submit"
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
              >
                Save Fee Structure
              </button>
            </form>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Name</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Class</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Term</th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-700">Total</th>
                  <th className="px-3 py-2 text-center font-semibold text-slate-700">Invoices</th>
                  {canManage && (
                    <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.fee_structures || []).map((fs) => (
                  <tr key={fs.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{fs.name}</td>
                    <td className="px-3 py-2 text-slate-700">{fs.class_name}</td>
                    <td className="px-3 py-2 text-slate-600">{fs.term_name}</td>
                    <td className="px-3 py-2 text-right font-semibold">{fs.total_amount}</td>
                    <td className="px-3 py-2 text-center">
                      {fs.invoice_count} / {fs.student_count}
                    </td>
                    {canManage && (
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => handleGenerateInvoices(fs.id)}
                          className="rounded bg-slate-900 px-3 py-1 text-xs font-medium text-white hover:bg-slate-800"
                        >
                          Generate Invoices
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: RESULT ACCESS CONTROL */}
      {tab === 'access' && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <input
            type="search"
            value={accessSearch}
            onChange={(e) => setAccessSearch(e.target.value)}
            placeholder="Search student, reg #, class..."
            aria-label="Search students"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:max-w-md"
          />
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Student</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Class</th>
                  <th className="px-3 py-2 text-center font-semibold text-slate-700">Access</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Reason</th>
                  {canManage && (
                    <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {accessPage.rows.map((st) => (
                  <tr key={st.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">
                      {st.name}{' '}
                      <span className="text-xs text-slate-500">({st.registration_number})</span>
                    </td>
                    <td className="px-3 py-2 text-slate-600">{st.class_label}</td>
                    <td className="px-3 py-2 text-center">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          st.blocked
                            ? 'bg-red-100 text-red-800'
                            : 'bg-emerald-100 text-emerald-800'
                        }`}
                      >
                        {st.blocked ? 'Blocked' : 'Allowed'}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <input
                        type="text"
                        value={reasonMap[st.id] ?? st.reason ?? ''}
                        onChange={(e) =>
                          setReasonMap((prev) => ({ ...prev, [st.id]: e.target.value }))
                        }
                        placeholder="Reason..."
                        className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                      />
                    </td>
                    {canManage && (
                      <td className="px-3 py-2 text-right space-x-2">
                        {st.blocked ? (
                          <button
                            type="button"
                            onClick={() => handleAccessAction(st.id, 'allow')}
                            className="rounded bg-emerald-700 px-2.5 py-1 text-xs font-medium text-white"
                          >
                            Allow
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleAccessAction(st.id, 'block')}
                            className="rounded bg-red-600 px-2.5 py-1 text-xs font-medium text-white"
                          >
                            Block
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {filteredStudents.length === 0 && (
            <p className="py-4 text-center text-sm text-slate-500">No students found.</p>
          )}
          <Pagination view={accessPage} size={pageSize} onPage={accessPage.go} onSize={setPageSize} />
        </div>
      )}
    </div>
  )
}