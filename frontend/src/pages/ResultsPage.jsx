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
  if (options.body) {
    // For file uploads the browser sets the content type itself.
    if (!(options.body instanceof FormData)) headers['Content-Type'] = 'application/json'
    headers['X-CSRFToken'] = getCsrfToken()
  }
  const res = await fetch(url, {
    credentials: 'same-origin',
    ...options,
    headers,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`)
  }
  return data
}

// Returns a short message when a typed score is not allowed, or '' when it is fine.
function getScoreError(rawValue, maxScore) {
  if (rawValue === '' || rawValue === null || rawValue === undefined) return ''
  const n = Number(rawValue)
  if (Number.isNaN(n)) return 'Numbers only'
  if (n < 0) return 'Cannot be below 0'
  if (maxScore !== undefined && maxScore !== null && n > Number(maxScore)) {
    return `Max is ${Number(maxScore)}`
  }
  return ''
}

// Looks at every cell of the sheet. Keys look like "<student_subject_id>_<assessment_id>".
function collectScoreErrors(sheetData) {
  const errors = {}
  const list = []
  for (const row of sheetData?.rows || []) {
    for (const asm of sheetData?.assessments || []) {
      const msg = getScoreError(row.scores?.[String(asm.id)], asm.score)
      if (msg) {
        errors[`${row.student_subject_id}_${asm.id}`] = msg
        list.push({ student: row.student_name, assessment: asm.name, message: msg })
      }
    }
  }
  return { errors, list }
}

const GRADE_META = [
  { grade: 'A', label: 'A (70+)', color: 'bg-emerald-600' },
  { grade: 'B', label: 'B (60–69)', color: 'bg-teal-500' },
  { grade: 'C', label: 'C (50–59)', color: 'bg-sky-500' },
  { grade: 'D', label: 'D (45–49)', color: 'bg-amber-500' },
  { grade: 'E', label: 'E (40–44)', color: 'bg-orange-500' },
  { grade: 'F', label: 'F (<40)', color: 'bg-red-500' },
]

function SheetSummaryChart({ rows }) {
  if (!rows || rows.length === 0) return null

  const counts = { A: 0, B: 0, C: 0, D: 0, E: 0, F: 0 }
  let sum = 0
  let highest = -Infinity
  let lowest = Infinity
  let passed = 0

  for (const r of rows) {
    const t = Number(r.total) || 0
    sum += t
    if (t > highest) highest = t
    if (t < lowest) lowest = t
    if (t >= 40) passed += 1
    if (counts[r.grade] !== undefined) counts[r.grade] += 1
  }

  const avg = (sum / rows.length).toFixed(1)
  const passRate = Math.round((passed / rows.length) * 100)
  const maxCount = Math.max(...Object.values(counts), 1)

  return (
    <div className="border-t border-slate-200 bg-slate-50/70 p-5 space-y-5">
      {/* Compact Breadcrumb / Stats Strip */}
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
        <span className="rounded-md bg-white px-2.5 py-1 font-medium text-slate-800 ring-1 ring-slate-200">
          {rows.length} Students
        </span>
        <span aria-hidden="true" className="text-slate-400">›</span>
        <span className="rounded-md bg-white px-2.5 py-1 font-medium text-slate-800 ring-1 ring-slate-200">
          Avg: <strong>{avg}</strong>
        </span>
        <span aria-hidden="true" className="text-slate-400">›</span>
        <span className="rounded-md bg-white px-2.5 py-1 font-medium text-emerald-700 ring-1 ring-slate-200">
          Pass Rate: <strong>{passRate}%</strong>
        </span>
        <span aria-hidden="true" className="text-slate-400">›</span>
        <span className="rounded-md bg-white px-2.5 py-1 font-medium text-slate-700 ring-1 ring-slate-200">
          High: <strong>{highest}</strong> / Low: <strong>{lowest}</strong>
        </span>
      </div>

      {/* Horizontal Grade Distribution Bar Chart */}
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600 mb-3">
          Grade Distribution
        </h3>
        <div className="space-y-2.5">
          {GRADE_META.map(({ grade, label, color }) => {
            const count = counts[grade]
            const widthPct = (count / maxCount) * 100
            const sharePct = Math.round((count / rows.length) * 100)
            return (
              <div key={grade} className="flex items-center gap-3 text-xs">
                <span className="w-20 shrink-0 font-medium text-slate-700">{label}</span>
                <div className="h-5 flex-1 overflow-hidden rounded bg-slate-100">
                  {count > 0 && (
                    <div
                      className={`h-full rounded transition-all duration-300 ${color}`}
                      style={{ width: `${widthPct}%` }}
                    />
                  )}
                </div>
                <span className="w-16 shrink-0 text-right font-mono text-slate-600">
                  {count} ({sharePct}%)
                </span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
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

export default function ResultsPage() {
  const [overview, setOverview] = useState(null)
  const [selectedTermId, setSelectedTermId] = useState('')
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState('sheets') // 'sheets' | 'domains-setup' | 'class-teacher'

  // Sheet editor state
  const [activeSheetId, setActiveSheetId] = useState(null)
  const [sheetData, setSheetData] = useState(null)
  const [sheetLoading, setSheetLoading] = useState(false)
  const [savingSheet, setSavingSheet] = useState(false)
  const [uploading, setUploading] = useState(false)

  // Bulk publish selection (Admin)
  const [selectedSheetIds, setSelectedSheetIds] = useState([])

  // Domain setup (Admin)
  const [domains, setDomains] = useState([])
  const [newDomainName, setNewDomainName] = useState('')
  const [newDomainCategory, setNewDomainCategory] = useState('affective')
  const [newDomainOrder, setNewDomainOrder] = useState(0)

  // Class teacher domain & comment editor
  const [selectedArmId, setSelectedArmId] = useState('')
  const [ctData, setCtData] = useState(null)
  const [savingCt, setSavingCt] = useState(false)

  const [popup, setPopup] = useState(null)

  // Pagination: the page each list is on, and how many rows a page holds.
  const [pageSize, setPageSize] = useState(PAGE_SIZES[0])
  const [pages, setPages] = useState({})
  const [sheetSearch, setSheetSearch] = useState('')

  const loadOverview = useCallback(async (termId = '') => {
    setLoading(true)
    try {
      const qs = termId ? `?term=${termId}` : ''
      const data = await apiRequest(`/api/results/${qs}`)
      setOverview(data)
      if (data.selected_term?.id) {
        setSelectedTermId(String(data.selected_term.id))
      }
      if (data.class_arms?.length && !selectedArmId) {
        setSelectedArmId(String(data.class_arms[0].id))
      }
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setLoading(false)
    }
  }, [selectedArmId])

  useEffect(() => {
    loadOverview()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const loadSheet = useCallback(async (sheetId) => {
    setSheetLoading(true)
    try {
      const data = await apiRequest(`/api/results/sheet/${sheetId}/`)
      setSheetData(data)
      setActiveSheetId(sheetId)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setSheetLoading(false)
    }
  }, [])

  const loadDomains = useCallback(async () => {
    try {
      const data = await apiRequest('/api/results/domains/')
      setDomains(data.domains || [])
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }, [])

  const loadClassTeacher = useCallback(async (armId, termId) => {
    if (!armId) return
    try {
      const qs = termId ? `?term=${termId}` : ''
      const data = await apiRequest(`/api/results/class-teacher/${armId}/${qs}`)
      setCtData(data)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }, [])

  useEffect(() => {
    if (tab === 'domains-setup' && overview?.is_admin) {
      loadDomains()
    } else if (tab === 'class-teacher' && selectedArmId) {
      loadClassTeacher(selectedArmId, selectedTermId)
    }
  }, [tab, selectedArmId, selectedTermId, overview?.is_admin, loadDomains, loadClassTeacher])

  async function handleOpenAssignment(assignmentId) {
    try {
      const res = await apiRequest(`/api/results/sheet/create/${assignmentId}/`, {
        method: 'POST',
        body: JSON.stringify({ term_id: Number(selectedTermId) }),
      })
      await loadSheet(res.sheet_id)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  function handleScoreChange(studentSubjectId, assessmentId, value, maxScore) {
    setSheetData((prev) => {
      if (!prev) return prev
      const rows = prev.rows.map((r) => {
        if (r.student_subject_id !== studentSubjectId) return r
        const nextScores = { ...r.scores, [String(assessmentId)]: value }
        let total = 0
        for (const asm of prev.assessments) {
          const raw = nextScores[String(asm.id)]
          const num = parseFloat(raw)
          if (!Number.isNaN(num)) {
            total += Math.max(0, Math.min(asm.score, num))
          }
        }
        const grade =
          total >= 70 ? 'A' : total >= 60 ? 'B' : total >= 50 ? 'C' : total >= 45 ? 'D' : total >= 40 ? 'E' : 'F'
        return { ...r, scores: nextScores, total: Number(total.toFixed(2)), grade }
      })
      return { ...prev, rows }
    })
  }

  // Puts the scores from the file into the boxes. Nothing is saved until Save Results is pressed.
  async function handleUploadSheet(e) {
    const file = e.target.files?.[0]
    e.target.value = '' // lets the same file be chosen again after fixing it
    if (!file || !sheetData) return
    setUploading(true)
    try {
      const body = new FormData()
      body.append('file', file)
      const res = await apiRequest(`/api/results/sheet/${sheetData.sheet.id}/import/`, { method: 'POST', body })

      for (const row of res.rows) {
        const current = sheetData.rows.find((r) => r.student_subject_id === row.student_subject_id)
        if (!current) continue
        for (const asm of sheetData.assessments) {
          const value = row.scores[String(asm.id)]
          if (value !== undefined) handleScoreChange(row.student_subject_id, asm.id, value, asm.score)
        }
      }

      const shown = res.problems.slice(0, 5).join(' ')
      const more = res.problems.length > 5 ? ` And ${res.problems.length - 5} more.` : ''
      if (res.rows.length === 0) {
        setPopup({ type: 'error', title: 'No scores found', message: shown ? shown + more : 'The score columns in that file are empty.' })
      } else {
        const filled = `Scores for ${res.rows.length} student(s) are now in the boxes. Check them, then press Save Results. They are NOT saved yet.`
        setPopup({
          type: res.problems.length ? 'error' : 'success',
          title: res.problems.length ? 'Uploaded with problems' : 'Uploaded - now save',
          message: res.problems.length ? `${filled} Skipped: ${shown}${more}` : filled,
        })
      }
    } catch (err) {
      setPopup({ type: 'error', title: 'Upload failed', message: err.message })
    } finally {
      setUploading(false)
    }
  }

  // The key says which list is showing. A different list starts again at page 1.
  const pageKey = (...parts) => JSON.stringify([selectedTermId, pageSize, ...parts])

  function setPage(name, key, page) {
    setPages((p) => ({ ...p, [name]: { key, page } }))
  }

  function paginate(name, list, ...parts) {
    const key = pageKey(...parts)
    const count = list.length
    const total = Math.max(1, Math.ceil(count / pageSize))
    const page = Math.min(pages[name]?.key === key ? pages[name].page : 1, total)
    const start = (page - 1) * pageSize
    return {
      rows: list.slice(start, start + pageSize),
      start,
      page,
      pages: total,
      count,
      from: count ? start + 1 : 0,
      to: Math.min(start + pageSize, count),
      go: (next) => setPage(name, key, next),
    }
  }

  async function handleSaveSheet() {
    if (!sheetData) return
    const check = collectScoreErrors(sheetData)
    if (check.list.length > 0) {
      const first = check.list
        .slice(0, 3)
        .map((e) => `${e.student} (${e.assessment}): ${e.message}`)
        .join('; ')
      const more = check.list.length > 3 ? ` and ${check.list.length - 3} more` : ''
      setPopup({
        type: 'error',
        title: 'Not saved - fix the red scores',
        message: `${check.list.length} score(s) are too high or invalid. ${first}${more}. Correct the cells shown in red, then press Save again.`,
      })
      // Turn to the page holding the first red cell.
      const bad = sheetData.rows.findIndex((r) =>
        sheetData.assessments.some((a) => check.errors[`${r.student_subject_id}_${a.id}`])
      )
      setPage('scores', pageKey(activeSheetId), Math.floor(bad / pageSize) + 1)
      return
    }
    setSavingSheet(true)
    try {
      const res = await apiRequest(`/api/results/sheet/${sheetData.sheet.id}/`, {
        method: 'POST',
        body: JSON.stringify({
          rows: sheetData.rows.map((r) => ({
            student_subject_id: r.student_subject_id,
            scores: r.scores,
          })),
        }),
      })
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadSheet(sheetData.sheet.id)
      await loadOverview(selectedTermId)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setSavingSheet(false)
    }
  }

  async function handleTogglePublish(sheetId) {
    try {
      const res = await apiRequest(`/api/results/sheet/${sheetId}/toggle-publish/`, {
        method: 'POST',
        body: JSON.stringify({}),
      })
      setPopup({ type: 'success', title: 'Updated', message: res.message })
      if (activeSheetId === sheetId) await loadSheet(sheetId)
      await loadOverview(selectedTermId)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleBulkPublish(action) {
    if (!selectedSheetIds.length) return
    try {
      const res = await apiRequest('/api/results/bulk-publish/', {
        method: 'POST',
        body: JSON.stringify({ sheet_ids: selectedSheetIds, action }),
      })
      setSelectedSheetIds([])
      setPopup({ type: 'success', title: 'Updated', message: res.message })
      await loadOverview(selectedTermId)
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleCreateDomain(e) {
    e.preventDefault()
    try {
      const res = await apiRequest('/api/results/domains/', {
        method: 'POST',
        body: JSON.stringify({
          name: newDomainName,
          category: newDomainCategory,
          order: Number(newDomainOrder),
          active: true,
        }),
      })
      setNewDomainName('')
      setNewDomainOrder(0)
      setPopup({ type: 'success', title: 'Created', message: res.message })
      await loadDomains()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleToggleDomainActive(domain) {
    try {
      await apiRequest(`/api/results/domains/${domain.id}/`, {
        method: 'POST',
        body: JSON.stringify({ active: !domain.active }),
      })
      await loadDomains()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleSaveClassTeacher() {
    if (!ctData) return
    setSavingCt(true)
    try {
      const res = await apiRequest(`/api/results/class-teacher/${selectedArmId}/`, {
        method: 'POST',
        body: JSON.stringify({
          term_id: Number(selectedTermId),
          students: ctData.students.map((st) => ({
            id: st.id,
            ratings: st.ratings,
            comment: st.comment,
          })),
        }),
      })
      setPopup({ type: 'success', title: 'Saved', message: res.message })
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setSavingCt(false)
    }
  }

  if (loading && !overview) {
    return <div className="p-6 text-sm text-slate-500">Loading results...</div>
  }

  const scoreCheck = collectScoreErrors(sheetData)
  const scoreErrors = scoreCheck.errors
  const errorCount = scoreCheck.list.length

  const q = sheetSearch.trim().toLowerCase()
  const filteredSheets = (overview?.result_sheets || []).filter((s) =>
    `${s.class_name} ${s.arm_name} ${s.subject_name} ${s.teacher_name}`.toLowerCase().includes(q)
  )
  const sheetPage = paginate('sheets', filteredSheets, sheetSearch)
  const scorePage = paginate('scores', sheetData?.rows || [], activeSheetId)
  const studentPage = paginate('students', ctData?.students || [], selectedArmId)
  const pageIds = sheetPage.rows.map((s) => s.id)

  return (
    <div className="space-y-6 p-4 md:p-6">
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

      {/* Header & Term switcher */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Results</h1>
          {overview?.session && (
            <p className="text-sm text-slate-600">Session: {overview.session.name}</p>
          )}
        </div>

        {overview?.terms?.length > 0 && (
          <div className="flex items-center gap-2">
            <label className="text-xs font-medium text-slate-600">Term:</label>
            <select
              value={selectedTermId}
              onChange={(e) => {
                setSelectedTermId(e.target.value)
                setActiveSheetId(null)
                setSheetData(null)
                loadOverview(e.target.value)
              }}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {overview.terms.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Role Navigation Tabs */}
      {overview && !overview.is_student && (
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
          <button
            type="button"
            onClick={() => {
              setTab('sheets')
              setActiveSheetId(null)
              setSheetData(null)
            }}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              tab === 'sheets'
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            {overview.is_admin ? 'All Result Sheets' : 'My Subject Sheets'}
          </button>

          {overview.is_teacher && overview.class_arms?.length > 0 && (
            <button
              type="button"
              onClick={() => setTab('class-teacher')}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${
                tab === 'class-teacher'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              Domains & Comments
            </button>
          )}

          {overview.is_admin && (
            <button
              type="button"
              onClick={() => setTab('domains-setup')}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${
                tab === 'domains-setup'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              Assessment Domains
            </button>
          )}
        </div>
      )}

      {/* STUDENT VIEW */}
      {overview?.is_student && overview.student_report && (
        <div className="space-y-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-bold text-slate-900">
              {overview.student_report.student_name}
            </h2>
            <p className="text-xs text-slate-500">
              {overview.student_report.registration_number} • {overview.student_report.class_label}
            </p>

            {overview.student_report.summary && (
              <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  ['Overall average', `${overview.student_report.summary.average.toFixed(2)}%`],
                  ['Overall grade', overview.student_report.summary.grade],
                  ['Position in class', overview.student_report.summary.position],
                  ['Number in class', overview.student_report.summary.class_size],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
                    <dd className="mt-1 text-2xl font-bold text-slate-900">{value}</dd>
                  </div>
                ))}
              </dl>
            )}
            {overview.student_report.summary?.position === 'Pending' && (
              <p className="mt-2 text-xs text-slate-500">
                Your class position appears once all your subject results are published.
              </p>
            )}

            {overview.student_report.restricted ? (
              <p className="mt-6 text-sm text-rose-700">
                Your results are restricted. Please see the school accounts office.
              </p>
            ) : overview.student_report.rows.length === 0 ? (
              <p className="mt-6 text-sm text-slate-500">
                No published results available for this term yet.
              </p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="px-3 py-2 text-left font-semibold text-slate-700">Subject</th>
                      {overview.student_report.rows[0].scores.map((s) => (
                        <th key={s.name} className="px-3 py-2 text-center font-semibold text-slate-700">
                          {s.name} ({s.max})
                        </th>
                      ))}
                      <th className="px-3 py-2 text-center font-semibold text-slate-700">Total</th>
                      <th className="px-3 py-2 text-center font-semibold text-slate-700">Grade</th>
                      <th className="px-3 py-2 text-center font-semibold text-slate-700">Position</th>
                      <th className="px-3 py-2 text-left font-semibold text-slate-700">Remark</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {overview.student_report.rows.map((r) => (
                      <tr key={r.subject}>
                        <td className="px-3 py-2 font-medium text-slate-900">{r.subject}</td>
                        {r.scores.map((s) => (
                          <td key={s.name} className="px-3 py-2 text-center text-slate-700">
                            {s.value ?? '—'}
                          </td>
                        ))}
                        <td className="px-3 py-2 text-center font-semibold">{r.total}</td>
                        <td className="px-3 py-2 text-center font-bold">{r.grade}</td>
                        <td className="px-3 py-2 text-center">{r.position}</td>
                        <td className="px-3 py-2 text-slate-600">{r.remark}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {overview.student_report.rows.length > 0 && (
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {[
                  ['Affective domain', overview.student_report.domains?.affective],
                  ['Psychomotor domain', overview.student_report.domains?.psychomotor],
                ].map(([title, items]) =>
                  items?.length ? (
                    <div key={title} className="rounded-lg border border-slate-200 p-3">
                      <h3 className="text-sm font-bold text-slate-800">{title}</h3>
                      <ul className="mt-2 divide-y divide-slate-100 text-sm">
                        {items.map((d) => (
                          <li key={d.name} className="flex justify-between py-1">
                            <span className="text-slate-700">{d.name}</span>
                            <span className="font-semibold text-slate-900">
                              {d.rating ? `${d.rating} / 5` : 'Not rated'}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null
                )}
              </div>
            )}

            {overview.student_report.teacher_comment && (
              <div className="mt-4 rounded-lg bg-slate-50 p-3 text-sm">
                <span className="font-semibold text-slate-800">Class Teacher Comment: </span>
                <span className="text-slate-700">{overview.student_report.teacher_comment}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* SHEET SCORE ENTRY / VIEW (Matches Bootstrap entry-card layout) */}
      {tab === 'sheets' && activeSheetId && (
        <div className="space-y-4">
          {sheetLoading || !sheetData ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
              Loading score sheet...
            </div>
          ) : (
            <>
              {/* HEADER */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-semibold text-slate-900">Enter Results</h2>
                  <p className="text-sm text-slate-600">
                    {sheetData.sheet.class_name} - {sheetData.sheet.arm_name} -{' '}
                    {sheetData.sheet.subject_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    {overview?.session?.name} | {sheetData.sheet.term_name} •{' '}
                    {sheetData.sheet.published ? 'Published (Locked)' : 'Draft (Editable)'}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setActiveSheetId(null)
                      setSheetData(null)
                    }}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    ← Back
                  </button>
                  <a
                    href={sheetData.export_url}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Export Excel
                  </a>
                  {!sheetData.sheet.published && (
                    <label className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 focus-within:ring-2 focus-within:ring-slate-400">
                      {uploading ? 'Uploading...' : 'Upload Excel'}
                      <input
                        type="file"
                        accept=".xlsx"
                        className="sr-only"
                        disabled={uploading}
                        onChange={handleUploadSheet}
                      />
                    </label>
                  )}
                  {overview?.is_admin && (
                    <button
                      type="button"
                      onClick={() => handleTogglePublish(sheetData.sheet.id)}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {sheetData.sheet.published ? 'Unpublish' : 'Publish'}
                    </button>
                  )}
                </div>
              </div>

              {/* RESULT ENTRY CARD */}
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
                  <strong className="text-sm text-slate-900">
                    {sheetData.sheet.subject_name}
                  </strong>
                  {!sheetData.sheet.published && (
                    <button
                      type="button"
                      onClick={handleSaveSheet}
                      disabled={savingSheet}
                      className="rounded-lg bg-[#5b7a94] px-4 py-2 text-xs font-medium text-white hover:bg-[#4a6478] disabled:opacity-50"
                    >
                      {savingSheet ? 'Saving...' : 'Save Results'}
                    </button>
                  )}
                </div>

                {errorCount > 0 && !sheetData.sheet.published && (
                  <div className="border-b border-red-200 bg-red-50 px-5 py-3 text-sm font-medium text-red-700">
                    {errorCount} score{errorCount === 1 ? '' : 's'} need fixing. Cells in red are
                    above the maximum or invalid, and the sheet cannot be saved until they are corrected.
                  </div>
                )}

                <div className="p-4">
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-sm">
                      <thead>
                        <tr className="bg-slate-50 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          <th className="border-b border-slate-200 px-3 py-2.5">#</th>
                          <th className="border-b border-slate-200 px-3 py-2.5">Student</th>
                          <th className="border-b border-slate-200 px-3 py-2.5">Admission No.</th>
                          {(sheetData.assessments || []).map((asm) => (
                            <th
                              key={asm.id}
                              className="border-b border-slate-200 px-3 py-2.5 text-center"
                            >
                              {asm.name}
                              <br />
                              <span className="font-normal text-slate-400">/ {asm.score}</span>
                            </th>
                          ))}
                          <th className="border-b border-slate-200 px-3 py-2.5 text-center">
                            Total
                          </th>
                          <th className="border-b border-slate-200 px-3 py-2.5 text-center">
                            Grade
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {sheetData.rows.length === 0 ? (
                          <tr>
                            <td
                              colSpan={(sheetData.assessments?.length || 0) + 5}
                              className="px-4 py-8 text-center text-sm text-slate-500"
                            >
                              No students found for this class, arm and subject.
                            </td>
                          </tr>
                        ) : (
                          scorePage.rows.map((row, idx) => (
                            <tr
                              key={row.student_subject_id}
                              className="border-b border-slate-200 hover:bg-slate-50"
                            >
                              <td className="px-3 py-2 text-slate-500">{scorePage.start + idx + 1}</td>
                              <td className="px-3 py-2 font-semibold text-slate-900">
                                {row.student_name}
                              </td>
                              <td className="px-3 py-2 font-mono text-xs text-slate-600">
                                {row.registration_number}
                              </td>
                              {(sheetData.assessments || []).map((asm) => (
                                <td key={asm.id} className="px-2 py-2 text-center">
                                  {(() => {
                                    const cellErr = scoreErrors[`${row.student_subject_id}_${asm.id}`]
                                    return (
                                      <div className="flex flex-col items-center">
                                        <input
                                          type="number"
                                          step="0.01"
                                          min="0"
                                          max={asm.score}
                                          disabled={sheetData.sheet.published}
                                          aria-invalid={Boolean(cellErr)}
                                          value={row.scores?.[String(asm.id)] ?? ''}
                                          onChange={(e) =>
                                            handleScoreChange(
                                              row.student_subject_id,
                                              asm.id,
                                              e.target.value,
                                              asm.score
                                            )
                                          }
                                          className={`w-[70px] rounded-md border px-2 py-1 text-center font-mono text-sm focus:outline-none focus:ring-2 disabled:bg-slate-100 disabled:text-slate-500 ${
                                            cellErr
                                              ? 'border-red-500 bg-red-50 text-red-700 focus:border-red-500 focus:ring-red-200'
                                              : 'border-slate-300 text-slate-900 focus:border-[#5b7a94] focus:ring-[#5b7a94]/20'
                                          }`}
                                        />
                                        {cellErr && (
                                          <span className="mt-0.5 text-[10px] font-semibold text-red-600">
                                            {cellErr}
                                          </span>
                                        )}
                                      </div>
                                    )
                                  })()}
                                </td>
                              ))}
                              <td className="px-3 py-2 text-center font-semibold text-slate-900">
                                {row.total}
                              </td>
                              <td className="px-3 py-2 text-center font-bold text-slate-900">
                                {row.grade}
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                  <Pagination view={scorePage} size={pageSize} onPage={scorePage.go} onSize={setPageSize} />
                </div>

                {sheetData.rows.length > 0 && !sheetData.sheet.published && (
                  <div className="flex justify-end border-t border-slate-200 px-5 py-3.5">
                    <button
                      type="button"
                      onClick={handleSaveSheet}
                      disabled={savingSheet}
                      className="rounded-lg bg-[#5b7a94] px-4 py-2 text-xs font-medium text-white hover:bg-[#4a6478] disabled:opacity-50"
                    >
                      {savingSheet ? 'Saving...' : 'Save Results'}
                    </button>
                  </div>
                )}


                                {sheetData.rows.length > 0 && (
                  <SheetSummaryChart rows={sheetData.rows} />
                )}

              </div>
            </>
          )}
        </div>
      )}
      {/* ADMIN SHEETS TABLE */}
      {tab === 'sheets' && !activeSheetId && overview?.is_admin && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">
              Term Result Sheets ({overview.result_sheets?.length || 0})
            </h2>
            {selectedSheetIds.length > 0 && (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => handleBulkPublish('publish')}
                  className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white"
                >
                  Publish Selected ({selectedSheetIds.length})
                </button>
                <button
                  type="button"
                  onClick={() => handleBulkPublish('unpublish')}
                  className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white"
                >
                  Unpublish Selected
                </button>
              </div>
            )}
          </div>

          {overview.result_sheets?.length > 0 && (
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="search"
                value={sheetSearch}
                onChange={(e) => setSheetSearch(e.target.value)}
                placeholder="Search class, subject, teacher..."
                aria-label="Search result sheets"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:max-w-md"
              />
              {filteredSheets.length > pageIds.length && (
                <button
                  type="button"
                  onClick={() => setSelectedSheetIds((prev) => [...new Set([...prev, ...filteredSheets.map((s) => s.id)])])}
                  className="text-xs font-medium text-slate-700 underline"
                >
                  Select all {filteredSheets.length}
                </button>
              )}
              {selectedSheetIds.length > 0 && (
                <button type="button" onClick={() => setSelectedSheetIds([])} className="text-xs font-medium text-slate-700 underline">
                  Clear selection
                </button>
              )}
            </div>
          )}

          {!overview.result_sheets?.length ? (
            <p className="text-sm text-slate-500">No result sheets found for this term.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-3 py-2 text-left">
                      <input
                        type="checkbox"
                        aria-label="Select every sheet on this page"
                        checked={pageIds.length > 0 && pageIds.every((id) => selectedSheetIds.includes(id))}
                        onChange={(e) =>
                          setSelectedSheetIds((prev) =>
                            e.target.checked
                              ? [...new Set([...prev, ...pageIds])]
                              : prev.filter((id) => !pageIds.includes(id))
                          )
                        }
                      />
                    </th>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Class / Arm</th>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Subject</th>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Teacher</th>
                    <th className="px-3 py-2 text-center font-semibold text-slate-700">Status</th>
                    <th className="px-3 py-2 text-right font-semibold text-slate-700">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sheetPage.rows.map((s) => (
                    <tr key={s.id}>
                      <td className="px-3 py-2">
                        <input
                          type="checkbox"
                          checked={selectedSheetIds.includes(s.id)}
                          onChange={(e) =>
                            setSelectedSheetIds((prev) =>
                              e.target.checked ? [...prev, s.id] : prev.filter((id) => id !== s.id)
                            )
                          }
                        />
                      </td>
                      <td className="px-3 py-2 font-medium text-slate-900">
                        {s.class_name} {s.arm_name}
                      </td>
                      <td className="px-3 py-2 text-slate-700">{s.subject_name}</td>
                      <td className="px-3 py-2 text-slate-600">{s.teacher_name}</td>
                      <td className="px-3 py-2 text-center">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            s.published
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {s.published ? 'Published' : 'Draft'}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-right space-x-2">
                        <button
                          type="button"
                          onClick={() => loadSheet(s.id)}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          onClick={() => handleTogglePublish(s.id)}
                          className="rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                        >
                          {s.published ? 'Unpublish' : 'Publish'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {overview.result_sheets?.length > 0 && filteredSheets.length === 0 && (
            <p className="text-sm text-slate-500">No sheets match your search.</p>
          )}
          <Pagination view={sheetPage} size={pageSize} onPage={sheetPage.go} onSize={setPageSize} />
        </div>
      )}

      {/* TEACHER ASSIGNMENTS LIST */}
      {tab === 'sheets' && !activeSheetId && overview?.is_teacher && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h2 className="text-base font-semibold text-slate-900">My Subject Assignments</h2>
          {!overview.assignments?.length ? (
            <p className="text-sm text-slate-500">No active subject assignments found.</p>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {overview.assignments.map((a) => (
                <div
                  key={a.id}
                  className="rounded-lg border border-slate-200 p-4 flex flex-col justify-between gap-3"
                >
                  <div>
                    <h3 className="font-semibold text-slate-900">{a.subject_name}</h3>
                    <p className="text-xs text-slate-600">
                      {a.class_name} {a.arm_name}
                    </p>
                    <span
                      className={`mt-2 inline-block rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        a.published
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {a.published ? 'Published' : a.sheet_id ? 'Draft Saved' : 'Not Started'}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      a.sheet_id ? loadSheet(a.sheet_id) : handleOpenAssignment(a.id)
                    }
                    className="w-full rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800"
                  >
                    {a.published ? 'View Scores' : 'Enter / Edit Scores'}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* CLASS TEACHER DOMAINS & COMMENTS */}
      {tab === 'class-teacher' && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <label className="text-sm font-medium text-slate-700">Class Arm:</label>
              <select
                value={selectedArmId}
                onChange={(e) => setSelectedArmId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {overview?.class_arms?.map((arm) => (
                  <option key={arm.id} value={arm.id}>
                    {arm.label}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={handleSaveClassTeacher}
              disabled={savingCt || !ctData}
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {savingCt ? 'Saving...' : 'Save Ratings & Comments'}
            </button>
          </div>

          {ctData && (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Student</th>
                    {ctData.domains.map((d) => (
                      <th key={d.id} className="px-2 py-2 text-center font-semibold text-slate-700">
                        <div>{d.name}</div>
                        <div className="text-[10px] font-normal text-slate-500">{d.category}</div>
                      </th>
                    ))}
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">
                      Teacher Comment
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {studentPage.rows.map((st) => (
                    <tr key={st.id}>
                      <td className="px-3 py-2 font-medium text-slate-900 whitespace-nowrap">
                        {st.name}
                      </td>
                      {ctData.domains.map((d) => (
                        <td key={d.id} className="px-2 py-1.5 text-center">
                          <select
                            value={st.ratings[String(d.id)] ?? ''}
                            onChange={(e) => {
                              const val = e.target.value
                              setCtData((prev) => ({
                                ...prev,
                                students: prev.students.map((item) =>
                                  item.id === st.id
                                    ? {
                                        ...item,
                                        ratings: { ...item.ratings, [String(d.id)]: val },
                                      }
                                    : item
                                ),
                              }))
                            }}
                            className="rounded border border-slate-300 px-1.5 py-1 text-xs"
                          >
                            <option value="">—</option>
                            {[1, 2, 3, 4, 5].map((n) => (
                              <option key={n} value={n}>
                                {n}
                              </option>
                            ))}
                          </select>
                        </td>
                      ))}
                      <td className="px-3 py-1.5">
                        <input
                          type="text"
                          value={st.comment}
                          onChange={(e) => {
                            const val = e.target.value
                            setCtData((prev) => ({
                              ...prev,
                              students: prev.students.map((item) =>
                                item.id === st.id ? { ...item, comment: val } : item
                              ),
                            }))
                          }}
                          placeholder="Enter comment..."
                          className="w-56 rounded border border-slate-300 px-2 py-1 text-xs"
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {ctData && <Pagination view={studentPage} size={pageSize} onPage={studentPage.go} onSize={setPageSize} />}
        </div>
      )}

      {/* ADMIN DOMAIN ASSESSMENT SETUP */}
      {tab === 'domains-setup' && overview?.is_admin && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-5">
          <h2 className="text-base font-semibold text-slate-900">
            Affective & Psychomotor Domains
          </h2>

          <form onSubmit={handleCreateDomain} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <input
              type="text"
              required
              value={newDomainName}
              onChange={(e) => setNewDomainName(e.target.value)}
              placeholder="Trait name (e.g. Punctuality)"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={newDomainCategory}
              onChange={(e) => setNewDomainCategory(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="affective">Affective Domain</option>
              <option value="psychomotor">Psychomotor</option>
            </select>
            <input
              type="number"
              value={newDomainOrder}
              onChange={(e) => setNewDomainOrder(e.target.value)}
              placeholder="Order"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Add Domain
            </button>
          </form>

          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50">
              <tr>
                <th className="px-3 py-2 text-left font-semibold text-slate-700">Name</th>
                <th className="px-3 py-2 text-left font-semibold text-slate-700">Category</th>
                <th className="px-3 py-2 text-center font-semibold text-slate-700">Order</th>
                <th className="px-3 py-2 text-center font-semibold text-slate-700">Status</th>
                <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {domains.map((d) => (
                <tr key={d.id}>
                  <td className="px-3 py-2 font-medium text-slate-900">{d.name}</td>
                  <td className="px-3 py-2 text-slate-600">{d.category_label}</td>
                  <td className="px-3 py-2 text-center">{d.order}</td>
                  <td className="px-3 py-2 text-center">
                    {d.active ? 'Active' : 'Inactive'}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      onClick={() => handleToggleDomainActive(d)}
                      className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {d.active ? 'Disable' : 'Enable'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}