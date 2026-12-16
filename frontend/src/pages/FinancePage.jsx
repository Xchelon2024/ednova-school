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

export default function FinancePage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [selectedTermId, setSelectedTermId] = useState('')
  const [tab, setTab] = useState('invoices') // 'invoices' | 'overview' | 'fees' | 'access'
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

  // Result access control state
  const [reasonMap, setReasonMap] = useState({})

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

  if (loading && !data) {
    return <div className="p-6 text-sm text-slate-500">Loading finance...</div>
  }

  const canManage = Boolean(data?.can_manage_finance)
  const summary = data?.summary || {}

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
    if (invStatus && inv.status !== invStatus) return false
    if (invSearch.trim()) {
      const q = invSearch.trim().toLowerCase()
      const hay = `${inv.invoice_number} ${inv.student_name} ${inv.registration_number}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })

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
                  filteredInvoices.map((inv) => (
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
                        <StatusBadge status={inv.status} label={inv.status_display} />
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
        </div>
      )}

      {/* TAB 2: SUMMARY */}
      {tab === 'overview' && (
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
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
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
              {(data?.students || []).map((st) => (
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
      )}
    </div>
  )
}