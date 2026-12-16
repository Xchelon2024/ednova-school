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

export default function AcademicsPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState('class-subjects') // 'class-subjects' | 'sessions' | 'terms' | 'classes-arms' | 'subjects'
  const [popup, setPopup] = useState(null)

  // ClassSubject filters & bulk create
  const [search, setSearch] = useState('')
  const [filterClassId, setFilterClassId] = useState('')
  const [filterCompulsory, setFilterCompulsory] = useState('')
  const [filterActive, setFilterActive] = useState('')

  const [bulkClassId, setBulkClassId] = useState('')
  const [bulkSubjectIds, setBulkSubjectIds] = useState([])
  const [bulkCompulsory, setBulkCompulsory] = useState(true)
  const [bulkActive, setBulkActive] = useState(true)

  // Session form
  const [sessionForm, setSessionForm] = useState({
    name: '',
    start_date: '',
    end_date: '',
    is_current: false,
  })
  const [editingSessionId, setEditingSessionId] = useState(null)

  // Term form
  const [termForm, setTermForm] = useState({
    academic_session_id: '',
    name: 'First',
    start_date: '',
    end_date: '',
    is_current: false,
  })
  const [editingTermId, setEditingTermId] = useState(null)

  // Class & Arm forms
  const [classForm, setClassForm] = useState({ name: '', description: '' })
  const [editingClassId, setEditingClassId] = useState(null)
  const [armForm, setArmForm] = useState({ academic_class_id: '', name: '' })
  const [editingArmId, setEditingArmId] = useState(null)

  // Subject form
  const [subjectForm, setSubjectForm] = useState({
    name: '',
    code: '',
    category: 'CORE',
    description: '',
  })
  const [editingSubjectId, setEditingSubjectId] = useState(null)

  const loadAcademics = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (search.trim()) params.set('search', search.trim())
      if (filterClassId) params.set('academic_class', filterClassId)
      if (filterCompulsory) params.set('is_compulsory', filterCompulsory)
      if (filterActive) params.set('active', filterActive)
      const qs = params.toString() ? `?${params.toString()}` : ''
      const res = await apiRequest(`/api/academics/${qs}`)
      setData(res)

      if (res.sessions?.length) {
        const currentSession = res.sessions.find((s) => s.is_current) || res.sessions[0]
        setTermForm((prev) => ({
          ...prev,
          academic_session_id: prev.academic_session_id || String(currentSession.id),
        }))
      }
      if (res.classes?.length) {
        setBulkClassId((prev) => prev || String(res.classes[0].id))
        setArmForm((prev) => ({
          ...prev,
          academic_class_id: prev.academic_class_id || String(res.classes[0].id),
        }))
      }
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setLoading(false)
    }
  }, [search, filterClassId, filterCompulsory, filterActive])

  useEffect(() => {
    loadAcademics()
  }, [loadAcademics])

  const canManage = Boolean(data?.can_manage)

  // --- Handlers ---

  async function handleSessionSubmit(e) {
    e.preventDefault()
    try {
      const url = editingSessionId
        ? `/api/academics/sessions/${editingSessionId}/`
        : '/api/academics/sessions/'
      const res = await apiRequest(url, {
        method: 'POST',
        body: JSON.stringify(sessionForm),
      })
      setSessionForm({ name: '', start_date: '', end_date: '', is_current: false })
      setEditingSessionId(null)
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleTermSubmit(e) {
    e.preventDefault()
    try {
      const url = editingTermId
        ? `/api/academics/terms/${editingTermId}/`
        : '/api/academics/terms/'
      const res = await apiRequest(url, {
        method: 'POST',
        body: JSON.stringify({
          ...termForm,
          academic_session_id: Number(termForm.academic_session_id),
        }),
      })
      setTermForm((prev) => ({
        ...prev,
        start_date: '',
        end_date: '',
        is_current: false,
      }))
      setEditingTermId(null)
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleClassSubmit(e) {
    e.preventDefault()
    try {
      const url = editingClassId
        ? `/api/academics/classes/${editingClassId}/`
        : '/api/academics/classes/'
      const res = await apiRequest(url, {
        method: 'POST',
        body: JSON.stringify(classForm),
      })
      setClassForm({ name: '', description: '' })
      setEditingClassId(null)
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleArmSubmit(e) {
    e.preventDefault()
    try {
      const url = editingArmId
        ? `/api/academics/arms/${editingArmId}/`
        : '/api/academics/arms/'
      const res = await apiRequest(url, {
        method: 'POST',
        body: JSON.stringify({
          ...armForm,
          academic_class_id: Number(armForm.academic_class_id),
        }),
      })
      setArmForm((prev) => ({ ...prev, name: '' }))
      setEditingArmId(null)
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleSubjectSubmit(e) {
    e.preventDefault()
    try {
      const url = editingSubjectId
        ? `/api/academics/subjects/${editingSubjectId}/`
        : '/api/academics/subjects/'
      const res = await apiRequest(url, {
        method: 'POST',
        body: JSON.stringify(subjectForm),
      })
      setSubjectForm({ name: '', code: '', category: 'CORE', description: '' })
      setEditingSubjectId(null)
      setPopup({ type: 'success', title: 'Saved', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleBulkAssignSubjects(e) {
    e.preventDefault()
    try {
      const res = await apiRequest('/api/academics/class-subjects/bulk/', {
        method: 'POST',
        body: JSON.stringify({
          academic_class_id: Number(bulkClassId),
          subject_ids: bulkSubjectIds,
          is_compulsory: bulkCompulsory,
          active: bulkActive,
        }),
      })
      setBulkSubjectIds([])
      setPopup({ type: 'success', title: 'Assigned', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleToggleClassSubject(cs) {
    try {
      const res = await apiRequest(`/api/academics/class-subjects/${cs.id}/`, {
        method: 'POST',
        body: JSON.stringify({ active: !cs.active }),
      })
      setPopup({ type: 'success', title: 'Updated', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  async function handleDeleteClassSubject(csId) {
    try {
      const res = await apiRequest(`/api/academics/class-subjects/${csId}/`, {
        method: 'DELETE',
      })
      setPopup({ type: 'success', title: 'Deleted', message: res.message })
      await loadAcademics()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  if (loading && !data) {
    return <div className="p-6 text-sm text-slate-500">Loading academics...</div>
  }

  const tabs = [
    { id: 'class-subjects', label: 'Class Subjects' },
    { id: 'sessions', label: 'Sessions' },
    { id: 'terms', label: 'Terms' },
    { id: 'classes-arms', label: 'Classes & Arms' },
    { id: 'subjects', label: 'Subjects' },
  ]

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

      <div>
        <h1 className="text-2xl font-bold text-slate-900">Academics</h1>
        <p className="text-sm text-slate-600">
          Manage sessions, terms, classes, arms, subjects, and class subject mappings.
        </p>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {tabs.map((t) => (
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

      {/* TAB 1: CLASS SUBJECTS */}
      {tab === 'class-subjects' && (
        <div className="space-y-6">
          {canManage && (
            <form
              onSubmit={handleBulkAssignSubjects}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
            >
              <h2 className="text-base font-semibold text-slate-900">
                Assign Subjects to Class
              </h2>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Academic Class
                  </label>
                  <select
                    value={bulkClassId}
                    onChange={(e) => setBulkClassId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {data?.classes?.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-end gap-4 pb-1">
                  <label className="flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={bulkCompulsory}
                      onChange={(e) => setBulkCompulsory(e.target.checked)}
                    />
                    Compulsory
                  </label>
                  <label className="flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={bulkActive}
                      onChange={(e) => setBulkActive(e.target.checked)}
                    />
                    Active
                  </label>
                </div>

                <div className="flex items-end justify-end">
                  <button
                    type="submit"
                    className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                  >
                    Assign Selected Subjects
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4 pt-2 border-t border-slate-100">
                {data?.subjects?.map((sub) => {
                  const checked = bulkSubjectIds.includes(sub.id)
                  return (
                    <label
                      key={sub.id}
                      className="flex items-center gap-2 rounded border border-slate-200 px-3 py-2 text-xs text-slate-800 cursor-pointer hover:bg-slate-50"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setBulkSubjectIds((prev) =>
                            e.target.checked ? [...prev, sub.id] : prev.filter((id) => id !== sub.id)
                          )
                        }
                      />
                      <span className="truncate">
                        {sub.name} ({sub.code})
                      </span>
                    </label>
                  )
                })}
              </div>
            </form>
          )}

          {/* Filter & Table */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search class, subject, code..."
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={filterClassId}
                onChange={(e) => setFilterClassId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">All Classes</option>
                {data?.classes?.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <select
                value={filterCompulsory}
                onChange={(e) => setFilterCompulsory(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Compulsory & Elective</option>
                <option value="true">Compulsory only</option>
                <option value="false">Elective only</option>
              </select>
              <select
                value={filterActive}
                onChange={(e) => setFilterActive(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">All Statuses</option>
                <option value="true">Active</option>
                <option value="false">Inactive</option>
              </select>
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Class</th>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Subject</th>
                    <th className="px-3 py-2 text-left font-semibold text-slate-700">Code</th>
                    <th className="px-3 py-2 text-center font-semibold text-slate-700">Type</th>
                    <th className="px-3 py-2 text-center font-semibold text-slate-700">Status</th>
                    {canManage && (
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Actions
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data?.class_subjects?.map((cs) => (
                    <tr key={cs.id}>
                      <td className="px-3 py-2 font-medium text-slate-900">
                        {cs.academic_class_name}
                      </td>
                      <td className="px-3 py-2 text-slate-700">{cs.subject_name}</td>
                      <td className="px-3 py-2 text-slate-600">{cs.subject_code}</td>
                      <td className="px-3 py-2 text-center">
                        {cs.is_compulsory ? 'Compulsory' : 'Elective'}
                      </td>
                      <td className="px-3 py-2 text-center">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            cs.active
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {cs.active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      {canManage && (
                        <td className="px-3 py-2 text-right space-x-2">
                          <button
                            type="button"
                            onClick={() => handleToggleClassSubject(cs)}
                            className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            {cs.active ? 'Disable' : 'Enable'}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteClassSubject(cs.id)}
                            className="rounded bg-red-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-700"
                          >
                            Remove
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: SESSIONS */}
      {tab === 'sessions' && (
        <div className="space-y-6">
          {canManage && (
            <form
              onSubmit={handleSessionSubmit}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm grid grid-cols-1 gap-3 sm:grid-cols-5 items-end"
            >
              <input
                type="text"
                required
                value={sessionForm.name}
                onChange={(e) => setSessionForm({ ...sessionForm, name: e.target.value })}
                placeholder="e.g. 2026/2027"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="date"
                required
                value={sessionForm.start_date}
                onChange={(e) => setSessionForm({ ...sessionForm, start_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="date"
                required
                value={sessionForm.end_date}
                onChange={(e) => setSessionForm({ ...sessionForm, end_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <label className="flex items-center gap-2 text-sm text-slate-700 pb-2">
                <input
                  type="checkbox"
                  checked={sessionForm.is_current}
                  onChange={(e) => setSessionForm({ ...sessionForm, is_current: e.target.checked })}
                />
                Current Session
              </label>
              <div className="flex gap-2">
                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                >
                  {editingSessionId ? 'Update' : 'Add Session'}
                </button>
                {editingSessionId && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingSessionId(null)
                      setSessionForm({ name: '', start_date: '', end_date: '', is_current: false })
                    }}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    Cancel
                  </button>
                )}
              </div>
            </form>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Session</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Start</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">End</th>
                  <th className="px-3 py-2 text-center font-semibold text-slate-700">Current</th>
                  {canManage && (
                    <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.sessions?.map((s) => (
                  <tr key={s.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{s.name}</td>
                    <td className="px-3 py-2 text-slate-600">{s.start_date}</td>
                    <td className="px-3 py-2 text-slate-600">{s.end_date}</td>
                    <td className="px-3 py-2 text-center">{s.is_current ? 'Current' : '—'}</td>
                    {canManage && (
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingSessionId(s.id)
                            setSessionForm({
                              name: s.name,
                              start_date: s.start_date,
                              end_date: s.end_date,
                              is_current: s.is_current,
                            })
                          }}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700"
                        >
                          Edit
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

      {/* TAB 3: TERMS */}
      {tab === 'terms' && (
        <div className="space-y-6">
          {canManage && (
            <form
              onSubmit={handleTermSubmit}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm grid grid-cols-1 gap-3 sm:grid-cols-6 items-end"
            >
              <select
                value={termForm.academic_session_id}
                onChange={(e) => setTermForm({ ...termForm, academic_session_id: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {data?.sessions?.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <select
                value={termForm.name}
                onChange={(e) => setTermForm({ ...termForm, name: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {data?.term_choices?.map((tc) => (
                  <option key={tc.value} value={tc.value}>
                    {tc.label}
                  </option>
                ))}
              </select>
              <input
                type="date"
                required
                value={termForm.start_date}
                onChange={(e) => setTermForm({ ...termForm, start_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="date"
                required
                value={termForm.end_date}
                onChange={(e) => setTermForm({ ...termForm, end_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <label className="flex items-center gap-2 text-sm text-slate-700 pb-2">
                <input
                  type="checkbox"
                  checked={termForm.is_current}
                  onChange={(e) => setTermForm({ ...termForm, is_current: e.target.checked })}
                />
                Current
              </label>
              <button
                type="submit"
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
              >
                {editingTermId ? 'Update Term' : 'Add Term'}
              </button>
            </form>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Term</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Session</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Dates</th>
                  <th className="px-3 py-2 text-center font-semibold text-slate-700">Current</th>
                  {canManage && (
                    <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.terms?.map((t) => (
                  <tr key={t.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{t.display_name}</td>
                    <td className="px-3 py-2 text-slate-600">{t.session_name}</td>
                    <td className="px-3 py-2 text-slate-600">
                      {t.start_date} → {t.end_date}
                    </td>
                    <td className="px-3 py-2 text-center">{t.is_current ? 'Current' : '—'}</td>
                    {canManage && (
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingTermId(t.id)
                            setTermForm({
                              academic_session_id: String(t.academic_session_id),
                              name: t.name,
                              start_date: t.start_date,
                              end_date: t.end_date,
                              is_current: t.is_current,
                            })
                          }}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700"
                        >
                          Edit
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

      {/* TAB 4: CLASSES & ARMS */}
      {tab === 'classes-arms' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Academic Classes</h2>
            {canManage && (
              <form onSubmit={handleClassSubmit} className="flex flex-wrap gap-2">
                <input
                  type="text"
                  required
                  value={classForm.name}
                  onChange={(e) => setClassForm({ ...classForm, name: e.target.value })}
                  placeholder="Class name (e.g. JSS 1)"
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="text"
                  value={classForm.description}
                  onChange={(e) => setClassForm({ ...classForm, description: e.target.value })}
                  placeholder="Description"
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white"
                >
                  {editingClassId ? 'Update' : 'Add'}
                </button>
              </form>
            )}
            <ul className="divide-y divide-slate-100 text-sm">
              {data?.classes?.map((c) => (
                <li key={c.id} className="flex items-center justify-between py-2">
                  <div>
                    <span className="font-medium text-slate-900">{c.name}</span>
                    {c.description && (
                      <span className="ml-2 text-xs text-slate-500">{c.description}</span>
                    )}
                  </div>
                  {canManage && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditingClassId(c.id)
                        setClassForm({ name: c.name, description: c.description })
                      }}
                      className="rounded border border-slate-300 px-2.5 py-1 text-xs"
                    >
                      Edit
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Class Arms</h2>
            {canManage && (
              <form onSubmit={handleArmSubmit} className="flex flex-wrap gap-2">
                <select
                  value={armForm.academic_class_id}
                  onChange={(e) => setArmForm({ ...armForm, academic_class_id: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {data?.classes?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  required
                  value={armForm.name}
                  onChange={(e) => setArmForm({ ...armForm, name: e.target.value })}
                  placeholder="Arm (e.g. A, Gold)"
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white"
                >
                  {editingArmId ? 'Update' : 'Add'}
                </button>
              </form>
            )}
            <ul className="divide-y divide-slate-100 text-sm">
              {data?.arms?.map((a) => (
                <li key={a.id} className="flex items-center justify-between py-2">
                  <span className="font-medium text-slate-900">{a.label}</span>
                  {canManage && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditingArmId(a.id)
                        setArmForm({ academic_class_id: String(a.academic_class_id), name: a.name })
                      }}
                      className="rounded border border-slate-300 px-2.5 py-1 text-xs"
                    >
                      Edit
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* TAB 5: SUBJECTS */}
      {tab === 'subjects' && (
        <div className="space-y-6">
          {canManage && (
            <form
              onSubmit={handleSubjectSubmit}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm grid grid-cols-1 gap-3 sm:grid-cols-5 items-end"
            >
              <input
                type="text"
                required
                value={subjectForm.name}
                onChange={(e) => setSubjectForm({ ...subjectForm, name: e.target.value })}
                placeholder="Subject name"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                required
                value={subjectForm.code}
                onChange={(e) => setSubjectForm({ ...subjectForm, code: e.target.value })}
                placeholder="Code (e.g. MTH101)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={subjectForm.category}
                onChange={(e) => setSubjectForm({ ...subjectForm, category: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {data?.category_choices?.map((cc) => (
                  <option key={cc.value} value={cc.value}>
                    {cc.label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={subjectForm.description}
                onChange={(e) => setSubjectForm({ ...subjectForm, description: e.target.value })}
                placeholder="Description"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white"
              >
                {editingSubjectId ? 'Update Subject' : 'Add Subject'}
              </button>
            </form>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Name</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Code</th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">Category</th>
                  {canManage && (
                    <th className="px-3 py-2 text-right font-semibold text-slate-700">Action</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.subjects?.map((sub) => (
                  <tr key={sub.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">{sub.name}</td>
                    <td className="px-3 py-2 text-slate-600">{sub.code}</td>
                    <td className="px-3 py-2 text-slate-600">{sub.category_label}</td>
                    {canManage && (
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingSubjectId(sub.id)
                            setSubjectForm({
                              name: sub.name,
                              code: sub.code,
                              category: sub.category,
                              description: sub.description,
                            })
                          }}
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs"
                        >
                          Edit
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
    </div>
  )
}