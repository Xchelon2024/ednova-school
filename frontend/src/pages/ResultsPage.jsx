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

export default function ReportsPage() {
  const [meta, setMeta] = useState(null)
  const [loading, setLoading] = useState(true)

  const [sessionId, setSessionId] = useState('')
  const [termId, setTermId] = useState('')
  const [classArmId, setClassArmId] = useState('')
  const [studentId, setStudentId] = useState('')
  const [search, setSearch] = useState('')
  const [reportType, setReportType] = useState('term') // 'term' | 'annual'

  const loadMetadata = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiRequest('/api/reports/')
      setMeta(res)
      if (res.active_session?.id) setSessionId(String(res.active_session.id))
      if (res.active_term?.id) setTermId(String(res.active_term.id))
      if (res.class_arms?.length) setClassArmId(String(res.class_arms[0].id))
    } catch {
      setMeta(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadMetadata()
  }, [loadMetadata])

  const students = useMemo(() => {
    const list = meta?.students || []
    return list.filter((st) => {
      if (classArmId && String(st.class_arm_id || '') !== String(classArmId)) {
        return false
      }
      if (search.trim()) {
        const q = search.trim().toLowerCase()
        const hay = `${st.name || ''} ${st.registration_number || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [meta?.students, classArmId, search])

  const selectedStudent = useMemo(
    () => students.find((s) => String(s.id) === String(studentId)) || students[0] || null,
    [students, studentId]
  )

  const effectiveSessionId = sessionId || '1'
  const effectiveTermId = termId || '1'
  const effectiveClassArmId = classArmId || '2'

  const getStudentUrl = (id) => {
    if (!id) return '/reports/dashboard/'
    if (reportType === 'annual') {
      return `/reports/reports/annual/${id}/${effectiveSessionId}/`
    }
    const qs = termId ? `?term=${encodeURIComponent(termId)}` : ''
    return `/reports/student/${id}/${qs}`
  }

  const bulkPdfUrl = `/reports/reports/class-arm/${effectiveClassArmId}/session/${effectiveSessionId}/term/${effectiveTermId}/bulk-pdf/`

  return (
    <div className="space-y-6 p-4 md:p-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports</h1>
          <p className="text-sm text-slate-600">
            Report cards and annual reports, ready to print.
            {meta?.active_term?.name ? ` · ${meta.active_term.name}` : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href="/reports/dashboard/"
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Report Dashboard
          </a>
          <a
            href={bulkPdfUrl}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
          >
            Download Class PDF
          </a>
        </div>
      </div>

      {/* Filters & Report Mode */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <h2 className="text-sm font-semibold text-slate-800">Report Selection</h2>
          <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => setReportType('term')}
              className={`rounded-md px-3 py-1.5 transition ${
                reportType === 'term'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Term Report Card
            </button>
            <button
              type="button"
              onClick={() => setReportType('annual')}
              className={`rounded-md px-3 py-1.5 transition ${
                reportType === 'annual'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Annual Report
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="block text-xs font-medium text-slate-600">Session</label>
            <select
              value={sessionId}
              onChange={(e) => setSessionId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {(meta?.sessions || []).length ? (
                meta.sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))
              ) : (
                <option value="1">Current Session (#1)</option>
              )}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600">Term</label>
            <select
              value={termId}
              disabled={reportType === 'annual'}
              onChange={(e) => setTermId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
            >
              {(meta?.terms || []).length ? (
                meta.terms.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))
              ) : (
                <option value="1">First Term (#1)</option>
              )}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600">Class Arm</label>
            <select
              value={classArmId}
              onChange={(e) => {
                setClassArmId(e.target.value)
                setStudentId('')
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {(meta?.class_arms || []).length ? (
                meta.class_arms.map((arm) => (
                  <option key={arm.id} value={arm.id}>
                    {arm.label || arm.name}
                  </option>
                ))
              ) : (
                <option value="2">Class Arm (#2)</option>
              )}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600">Search Student</label>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Name or reg number..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
      </div>

      {/* Primary Action Cards */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Single Student Card</h3>
            <p className="mt-1 text-xs text-slate-500">
              {reportType === 'annual'
                ? 'Open the annual report card for the selected student and session.'
                : 'Open the term report card for the selected student.'}
            </p>

            {students.length > 0 && (
              <div className="mt-3">
                <label className="block text-xs font-medium text-slate-600">Student</label>
                <select
                  value={selectedStudent?.id || ''}
                  onChange={(e) => setStudentId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {students.map((st) => (
                    <option key={st.id} value={st.id}>
                      {st.name} {st.registration_number ? `(${st.registration_number})` : ''}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="mt-4">
            <a
              href={getStudentUrl(selectedStudent?.id)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex w-full items-center justify-center rounded-lg bg-[#5b7a94] px-4 py-2 text-sm font-semibold text-white hover:opacity-95"
            >
              {reportType === 'annual' ? 'Open Annual Report' : 'Open Report Card'}
            </a>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Whole Class PDF</h3>
            <p className="mt-1 text-xs text-slate-500">
              Download the bulk PDF for the chosen class arm, session, and term.
            </p>
          </div>

          <div className="mt-4">
            <a
              href={bulkPdfUrl}
              className="inline-flex w-full items-center justify-center rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Download Class PDF
            </a>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Full Dashboard</h3>
            <p className="mt-1 text-xs text-slate-500">
              Open the full Django report card dashboard for class summaries, access toggles, and
              class teacher lists.
            </p>
          </div>

          <div className="mt-4 flex gap-2">
            <a
              href="/reports/dashboard/"
              className="inline-flex flex-1 items-center justify-center rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              Dashboard
            </a>
            <a
              href="/reports/my-class/students/"
              className="inline-flex flex-1 items-center justify-center rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              My Class
            </a>
          </div>
        </div>
      </div>

      {/* Filtered Student Table */}
      {!loading && students.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">
            Students ({students.length})
          </h3>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Student</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Reg #</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Class Arm</th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students.map((st) => (
                  <tr key={st.id} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-medium text-slate-900">{st.name}</td>
                    <td className="px-3 py-2 text-slate-600">{st.registration_number || '—'}</td>
                    <td className="px-3 py-2 text-slate-600">{st.class_arm_name || '—'}</td>
                    <td className="px-3 py-2 text-right">
                      <a
                        href={getStudentUrl(st.id)}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                      >
                        {reportType === 'annual' ? 'Annual Card' : 'View Card'}
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}