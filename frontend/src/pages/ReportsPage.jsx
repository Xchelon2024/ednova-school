import { useCallback, useEffect, useMemo, useState } from 'react'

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

function financeBadgeClass(status) {
  if (status === 'Paid') return 'bg-emerald-600 text-white'
  if (status === 'Partial') return 'bg-amber-500 text-slate-950'
  return 'bg-rose-600 text-white'
}

export default function ReportsPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [sessionId, setSessionId] = useState('')
  const [termId, setTermId] = useState('')
  const [activeArmId, setActiveArmId] = useState('')

  // Selected student IDs per class arm: { [armId]: [studentId, ...] }
  const [selectedByArm, setSelectedByArm] = useState({})

  // Individual access modal state: { student, action: 'allow' | 'block', reason }
  const [accessModal, setAccessModal] = useState(null)

  // Bulk access modal state: { armId, armLabel, action: 'allow' | 'block', reason }
  const [bulkModal, setBulkModal] = useState(null)

  const [submitting, setSubmitting] = useState(false)

  const loadDashboard = useCallback(async (sId = '', tId = '') => {
    setLoading(true)
    setError('')
    try {
      const qs = new URLSearchParams()
      if (sId) qs.set('session', sId)
      if (tId) qs.set('term', tId)
      const url = `/api/reports/${qs.toString() ? `?${qs.toString()}` : ''}`
      const res = await apiRequest(url)
      setData(res)
      if (res.active_session?.id) setSessionId(String(res.active_session.id))
      if (res.active_term?.id) setTermId(String(res.active_term.id))

      const arms = res.class_arms || []
      setActiveArmId((prev) => {
        if (prev && arms.some((a) => String(a.id) === String(prev))) return prev
        return arms.length ? String(arms[0].id) : ''
      })
    } catch (err) {
      setError(err.message || 'Failed to load report cards dashboard.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard])

  const classArms = useMemo(() => data?.class_arms || [], [data?.class_arms])
  const currentArm = useMemo(
    () => classArms.find((a) => String(a.id) === String(activeArmId)) || classArms[0] || null,
    [classArms, activeArmId]
  )

  const currentArmStudents = useMemo(() => currentArm?.students || [], [currentArm])
  const selectedIdsInArm = useMemo(
    () => (currentArm ? selectedByArm[currentArm.id] || [] : []),
    [currentArm, selectedByArm]
  )

  const allSelectedInArm =
    currentArmStudents.length > 0 &&
    currentArmStudents.every((st) => selectedIdsInArm.includes(st.id))

  const toggleSelectAllInArm = () => {
    if (!currentArm) return
    setSelectedByArm((prev) => ({
      ...prev,
      [currentArm.id]: allSelectedInArm ? [] : currentArmStudents.map((st) => st.id),
    }))
  }

  const toggleSelectStudent = (armId, studentId) => {
    setSelectedByArm((prev) => {
      const current = prev[armId] || []
      const exists = current.includes(studentId)
      return {
        ...prev,
        [armId]: exists ? current.filter((id) => id !== studentId) : [...current, studentId],
      }
    })
  }

  const handleIndividualSubmit = async (e) => {
    e.preventDefault()
    if (!accessModal?.student) return
    setSubmitting(true)
    setError('')
    try {
      const formBody = new URLSearchParams()
      formBody.set('action', accessModal.action)
      formBody.set('reason', accessModal.reason || '')
      if (sessionId) formBody.set('session_id', sessionId)
      if (termId) formBody.set('term_id', termId)

      const res = await fetch(`/reports/dashboard/${accessModal.student.id}/toggle-access/`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: formBody.toString(),
      })
      if (!res.ok) {
        throw new Error(`Could not update access (${res.status})`)
      }
      setAccessModal(null)
      await loadDashboard(sessionId, termId)
    } catch (err) {
      setError(err.message || 'Failed to update access status.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleBulkSubmit = async (e) => {
    e.preventDefault()
    if (!bulkModal?.armId) return
    setSubmitting(true)
    setError('')
    try {
      const idsToUpdate =
        selectedByArm[bulkModal.armId]?.length > 0
          ? selectedByArm[bulkModal.armId]
          : (classArms.find((a) => String(a.id) === String(bulkModal.armId))?.students || []).map(
              (s) => s.id
            )

      const formBody = new URLSearchParams()
      formBody.set('action', bulkModal.action)
      formBody.set('reason', bulkModal.reason || '')
      if (sessionId) formBody.set('session_id', sessionId)
      if (termId) formBody.set('term_id', termId)
      idsToUpdate.forEach((id) => formBody.append('student_ids', String(id)))

      const res = await fetch(`/reports/class-arm/${bulkModal.armId}/bulk-access/`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: formBody.toString(),
      })
      if (!res.ok) {
        throw new Error(`Bulk access update failed (${res.status})`)
      }
      setBulkModal(null)
      await loadDashboard(sessionId, termId)
    } catch (err) {
      setError(err.message || 'Failed to apply bulk access change.')
    } finally {
      setSubmitting(false)
    }
  }

  const bulkPdfUrl =
    currentArm && sessionId && termId
      ? `/reports/reports/class-arm/${currentArm.id}/session/${sessionId}/term/${termId}/bulk-pdf/`
      : '#'

  return (
    <div className="space-y-6 p-4 md:p-6">
      {/* Page Header & Session/Term Filter */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">REPORT CARDS</h1>
          <p className="mt-1 text-sm text-slate-500">
            {data?.active_session?.name || '—'} • {data?.active_term?.name || '—'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={sessionId}
            onChange={(e) => {
              const nextSession = e.target.value
              setSessionId(nextSession)
              loadDashboard(nextSession, '')
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
          >
            {(data?.sessions || []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <select
            value={termId}
            onChange={(e) => {
              const nextTerm = e.target.value
              setTermId(nextTerm)
              loadDashboard(sessionId, nextTerm)
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
          >
            {(data?.terms || []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Summary Cards (only when finance figures are permitted) */}
      {data?.show_finance && data?.summary && (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="rounded-xl border border-slate-200/80 bg-white p-4 text-center shadow-sm">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Total Students
            </div>
            <div className="mt-1 text-3xl font-bold text-blue-600">
              {data.summary.total_students}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200/80 bg-white p-4 text-center shadow-sm">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Fully Paid
            </div>
            <div className="mt-1 text-3xl font-bold text-emerald-600">
              {data.summary.fully_paid}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200/80 bg-white p-4 text-center shadow-sm">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Partial Payment
            </div>
            <div className="mt-1 text-3xl font-bold text-amber-500">
              {data.summary.partial_payment}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200/80 bg-white p-4 text-center shadow-sm">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Unpaid
            </div>
            <div className="mt-1 text-3xl font-bold text-rose-600">{data.summary.unpaid}</div>
          </div>
        </div>
      )}

      {/* Class Arms Tabs + Student Table */}
      <div className="rounded-xl border border-slate-200/80 bg-white shadow-sm">
        <div className="border-b border-slate-200 px-5 pt-4">
          <h2 className="mb-3 text-base font-bold text-slate-900">Class Arms</h2>
          <div className="flex gap-2 overflow-x-auto">
            {classArms.map((arm) => {
              const isActive = currentArm && String(arm.id) === String(currentArm.id)
              return (
                <button
                  key={arm.id}
                  type="button"
                  onClick={() => setActiveArmId(String(arm.id))}
                  className={`inline-flex shrink-0 items-center gap-2 rounded-t-lg border-b-2 px-4 py-2.5 text-sm font-semibold transition ${
                    isActive
                      ? 'border-blue-600 bg-blue-50/50 text-blue-700'
                      : 'border-transparent text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  <span>{arm.label}</span>
                  <span className="rounded-full bg-slate-600 px-2 py-0.5 text-xs font-semibold text-white">
                    {arm.students.length}
                  </span>
                </button>
              )
            })}
          </div>
        </div>

        <div className="p-5">
          {loading ? (
            <div className="py-10 text-center text-sm text-slate-500">
              Loading report cards...
            </div>
          ) : !currentArm ? (
            <div className="py-10 text-center text-sm text-slate-500">
              No class arms available for your account.
            </div>
          ) : (
            <div className="space-y-4">
              {/* Arm Header & Bulk Actions */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-base font-bold text-slate-700">
                  {currentArm.label}{' '}
                  <span className="font-normal text-slate-500">
                    ({currentArmStudents.length} Students)
                  </span>
                </h3>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setBulkModal({
                        armId: currentArm.id,
                        armLabel: currentArm.label,
                        action: 'allow',
                        reason: '',
                      })
                    }
                    className="rounded-lg border border-emerald-600 px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
                  >
                    Bulk Allow
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      setBulkModal({
                        armId: currentArm.id,
                        armLabel: currentArm.label,
                        action: 'block',
                        reason: 'Outstanding school fees.',
                      })
                    }
                    className="rounded-lg border border-rose-600 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                  >
                    Bulk Restrict
                  </button>

                  <a
                    href={bulkPdfUrl}
                    className="rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    Download Bulk Class PDF
                  </a>
                </div>
              </div>

              {/* Students Table */}
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="w-9 px-3 py-2.5 text-center">
                        <input
                          type="checkbox"
                          checked={allSelectedInArm}
                          onChange={toggleSelectAllInArm}
                          className="h-4 w-4 rounded border-slate-300"
                        />
                      </th>
                      <th className="px-3 py-2.5 text-left font-semibold text-slate-700">#</th>
                      <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                        Student
                      </th>
                      <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                        Reg No
                      </th>
                      {data?.show_finance && (
                        <>
                          <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                            Billed
                          </th>
                          <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                            Paid
                          </th>
                          <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                            Balance
                          </th>
                          <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                            Finance
                          </th>
                        </>
                      )}
                      <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                        Access Status
                      </th>
                      <th className="px-3 py-2.5 text-center font-semibold text-slate-700">
                        Action
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {currentArmStudents.map((st, idx) => {
                      const isChecked = selectedIdsInArm.includes(st.id)
                      const fin = st.finance
                      return (
                        <tr key={st.id} className="hover:bg-slate-50">
                          <td className="px-3 py-2.5 text-center">
                            <input
                              type="checkbox"
                              checked={isChecked}
                              onChange={() => toggleSelectStudent(currentArm.id, st.id)}
                              className="h-4 w-4 rounded border-slate-300"
                            />
                          </td>
                          <td className="px-3 py-2.5 text-slate-600">{idx + 1}</td>
                          <td className="px-3 py-2.5 font-semibold text-slate-900">{st.name}</td>
                          <td className="px-3 py-2.5 font-mono text-xs text-rose-600">
                            {st.registration_number || '—'}
                          </td>
                          {data?.show_finance && (
                            <>
                              <td className="px-3 py-2.5 font-mono text-slate-700">
                                ₦{fin?.billed ?? '0.00'}
                              </td>
                              <td className="px-3 py-2.5 font-mono text-slate-700">
                                ₦{fin?.paid ?? '0.00'}
                              </td>
                              <td className="px-3 py-2.5 font-mono font-semibold text-rose-600">
                                ₦{fin?.balance ?? '0.00'}
                              </td>
                              <td className="px-3 py-2.5">
                                <span
                                  className={`inline-block rounded px-2 py-0.5 text-xs font-semibold ${financeBadgeClass(
                                    fin?.status
                                  )}`}
                                >
                                  {fin?.status || 'Unpaid'}
                                </span>
                              </td>
                            </>
                          )}
                          <td className="px-3 py-2.5">
                            {st.access_allowed ? (
                              <span className="inline-block rounded bg-emerald-600 px-2 py-0.5 text-xs font-semibold text-white">
                                Allowed
                              </span>
                            ) : (
                              <span className="inline-block rounded bg-rose-600 px-2 py-0.5 text-xs font-semibold text-white">
                                Restricted
                              </span>
                            )}
                          </td>
                          <td className="px-3 py-2.5 text-center">
                            <div className="inline-flex items-center gap-1.5">
                              <a
                                href={`/reports/student/${st.id}/`}
                                className="rounded border border-blue-600 px-2.5 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-50"
                              >
                                Term
                              </a>
                              {/third|3rd/i.test(data?.active_term?.name || '') && (
                                <a
                                  href={`/reports/reports/annual/${st.id}/${sessionId}/`}
                                  className="rounded border border-blue-600 px-2.5 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-50"
                                >
                                  Annual
                                </a>
                              )}

                              {st.access_allowed ? (
                                <button
                                  type="button"
                                  onClick={() =>
                                    setAccessModal({
                                      student: st,
                                      action: 'block',
                                      reason: st.access_reason || 'Outstanding school fees.',
                                    })
                                  }
                                  className="rounded border border-rose-600 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                                >
                                  Restrict
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() =>
                                    setAccessModal({
                                      student: st,
                                      action: 'allow',
                                      reason: '',
                                    })
                                  }
                                  className="rounded border border-emerald-600 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
                                >
                                  Allow
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Individual Access Control Modal */}
      {accessModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <form onSubmit={handleIndividualSubmit} className="space-y-4">
              <h3 className="text-lg font-bold text-slate-900">
                {accessModal.action === 'block'
                  ? `Restrict Access - ${accessModal.student.name}`
                  : `Allow Access - ${accessModal.student.name}`}
              </h3>

              {accessModal.action === 'block' ? (
                <>
                  <p className="text-sm text-slate-600">
                    Restricting access prevents this student or parent from viewing or downloading
                    their terminal report card.
                  </p>
                  <div>
                    <label className="block text-sm font-semibold text-slate-700">
                      Reason for Restriction
                    </label>
                    <input
                      type="text"
                      value={accessModal.reason}
                      onChange={(e) => setAccessModal({ ...accessModal, reason: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </>
              ) : (
                <p className="text-sm text-slate-600">
                  Allowing access lets this student or parent view and download their terminal report
                  card.
                </p>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setAccessModal(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className={`rounded-lg px-4 py-2 text-sm font-semibold text-white ${
                    accessModal.action === 'block'
                      ? 'bg-rose-600 hover:bg-rose-700'
                      : 'bg-emerald-600 hover:bg-emerald-700'
                  }`}
                >
                  {submitting
                    ? 'Saving...'
                    : accessModal.action === 'block'
                    ? 'Confirm & Restrict Access'
                    : 'Confirm & Allow Access'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bulk Access Control Modal */}
      {bulkModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
            <form onSubmit={handleBulkSubmit} className="space-y-4">
              <h3 className="text-lg font-bold text-slate-900">
                {bulkModal.action === 'block'
                  ? `Bulk Restrict - ${bulkModal.armLabel}`
                  : `Bulk Allow - ${bulkModal.armLabel}`}
              </h3>
              <p className="text-sm text-slate-600">
                {(selectedByArm[bulkModal.armId]?.length || 0) > 0
                  ? `Applies to ${selectedByArm[bulkModal.armId].length} selected student(s) in ${
                      bulkModal.armLabel
                    }.`
                  : `Applies to all students in ${bulkModal.armLabel}.`}
              </p>

              {bulkModal.action === 'block' && (
                <div>
                  <label className="block text-sm font-semibold text-slate-700">
                    Reason for Restriction
                  </label>
                  <input
                    type="text"
                    value={bulkModal.reason}
                    onChange={(e) => setBulkModal({ ...bulkModal, reason: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setBulkModal(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className={`rounded-lg px-4 py-2 text-sm font-semibold text-white ${
                    bulkModal.action === 'block'
                      ? 'bg-rose-600 hover:bg-rose-700'
                      : 'bg-emerald-600 hover:bg-emerald-700'
                  }`}
                >
                  {submitting
                    ? 'Applying...'
                    : bulkModal.action === 'block'
                    ? 'Confirm Bulk Restrict'
                    : 'Confirm Bulk Allow'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
