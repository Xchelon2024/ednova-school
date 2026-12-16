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
    headers['Content-Type'] = 'application/json'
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

export default function MessagesPage() {
  const [inbox, setInbox] = useState({
    is_student: false,
    unread_count: 0,
    categories: [],
    threads: [],
    students: [],
    class_arms: [],
  })
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)

  const [selectedThreadId, setSelectedThreadId] = useState(null)
  const [activeThread, setActiveThread] = useState(null)
  const [threadLoading, setThreadLoading] = useState(false)
  const [replyBody, setReplyBody] = useState('')
  const [sendingReply, setSendingReply] = useState(false)

  // New message / class notice composer
  const [showCompose, setShowCompose] = useState(false)
  const [targetType, setTargetType] = useState('student')
  const [studentId, setStudentId] = useState('')
  const [classArmId, setClassArmId] = useState('')
  const [subject, setSubject] = useState('')
  const [category, setCategory] = useState('GENERAL')
  const [body, setBody] = useState('')
  const [creating, setCreating] = useState(false)

  const [popup, setPopup] = useState(null) // { type: 'success' | 'error', title: string, message: string }

  const loadInbox = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (filter) params.set('filter', filter)
      if (search.trim()) params.set('q', search.trim())
      const data = await apiRequest(`/api/communications/?${params.toString()}`)
      setInbox(data)
      if (!inbox.is_student) {
        if (!studentId && data.students?.length) setStudentId(String(data.students[0].id))
        if (!classArmId && data.class_arms?.length) setClassArmId(String(data.class_arms[0].id))
      }
      if (data.categories?.length && !data.categories.some((c) => c.value === category)) {
        setCategory(data.categories[0].value)
      }
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setLoading(false)
    }
  }, [filter, search]) // eslint-disable-line react-hooks/exhaustive-deps

  const loadThread = useCallback(async (threadId) => {
    if (!threadId) return
    setThreadLoading(true)
    try {
      const data = await apiRequest(`/api/communications/${threadId}/`)
      setActiveThread(data.thread)
      setInbox((prev) => ({
        ...prev,
        threads: prev.threads.map((t) =>
          t.id === threadId ? { ...t, is_read: true } : t
        ),
      }))
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setThreadLoading(false)
    }
  }, [])

  useEffect(() => {
    loadInbox()
  }, [loadInbox])

  useEffect(() => {
    if (selectedThreadId) {
      loadThread(selectedThreadId)
    }
  }, [selectedThreadId, loadThread])

  async function handleCreateThread(e) {
    e.preventDefault()
    setCreating(true)
    try {
      const payload = {
        subject: subject.trim(),
        category,
        body: body.trim(),
      }
      if (!inbox.is_student) {
        payload.target_type = targetType
        if (targetType === 'class_arm') {
          payload.class_arm_id = Number(classArmId)
        } else {
          payload.student_id = Number(studentId)
        }
      }
      const res = await apiRequest('/api/communications/new/', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      setSubject('')
      setBody('')
      setShowCompose(false)
      setPopup({ type: 'success', title: 'Sent', message: res.message || 'Message sent.' })
      await loadInbox()
      if (res.thread?.id) {
        setSelectedThreadId(res.thread.id)
        setActiveThread(res.thread)
      }
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setCreating(false)
    }
  }

  async function handleSendReply(e) {
    e.preventDefault()
    if (!activeThread || !replyBody.trim()) return
    setSendingReply(true)
    try {
      const res = await apiRequest(`/api/communications/${activeThread.id}/`, {
        method: 'POST',
        body: JSON.stringify({ body: replyBody.trim() }),
      })
      setReplyBody('')
      setActiveThread(res.thread)
      await loadInbox()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    } finally {
      setSendingReply(false)
    }
  }

  async function handleToggleStatus() {
    if (!activeThread) return
    try {
      const res = await apiRequest(`/api/communications/${activeThread.id}/toggle-status/`, {
        method: 'POST',
        body: JSON.stringify({}),
      })
      setActiveThread(res.thread)
      setPopup({ type: 'success', title: 'Status Updated', message: res.message })
      await loadInbox()
    } catch (err) {
      setPopup({ type: 'error', title: 'Action Failed', message: err.message })
    }
  }

  return (
    <div className="space-y-6 p-4 md:p-6">
      {popup && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl border">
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

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Messages</h1>
          <p className="text-sm text-slate-600">
            Unread conversations:{' '}
            <span className="font-semibold text-slate-900">{inbox.unread_count}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCompose((v) => !v)}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          {showCompose ? 'Close Composer' : inbox.is_student ? 'Message Admin' : 'New Message / Notice'}
        </button>
      </div>

      {showCompose && (
        <form
          onSubmit={handleCreateThread}
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
        >
          <h2 className="text-base font-semibold text-slate-900">
            {inbox.is_student ? 'Send Message to Administration' : 'Send Message or Class Notice'}
          </h2>

          {!inbox.is_student && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Recipient Type
                </label>
                <select
                  value={targetType}
                  onChange={(e) => setTargetType(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="student">Single Student</option>
                  <option value="class_arm">Entire Class Arm (Notice)</option>
                </select>
              </div>

              {targetType === 'class_arm' ? (
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Class Arm
                  </label>
                  <select
                    value={classArmId}
                    onChange={(e) => setClassArmId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {inbox.class_arms.map((arm) => (
                      <option key={arm.id} value={arm.id}>
                        {arm.name}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Student
                  </label>
                  <select
                    value={studentId}
                    onChange={(e) => setStudentId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {inbox.students.map((st) => (
                      <option key={st.id} value={st.id}>
                        {st.name} {st.class_label ? `(${st.class_label})` : ''}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700 mb-1">Subject</label>
              <input
                type="text"
                required
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Enter subject"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {inbox.categories.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Message</label>
            <textarea
              rows={4}
              required
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write your message..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCompose(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {creating ? 'Sending...' : 'Send'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Thread list */}
        <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
          <div className="flex flex-wrap gap-2">
            {['all', 'unread', 'open', 'closed'].map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilter(f)}
                className={`rounded-full px-3 py-1 text-xs font-medium capitalize ${
                  filter === f
                    ? 'bg-slate-900 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {f}
              </button>
            ))}
          </div>

          {!inbox.is_student && (
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search subject, student, reg no..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          )}

          {loading ? (
            <p className="py-8 text-center text-sm text-slate-500">Loading threads...</p>
          ) : inbox.threads.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">No conversations found.</p>
          ) : (
            <ul className="divide-y divide-slate-100 max-h-[520px] overflow-y-auto">
              {inbox.threads.map((t) => {
                const isSelected = t.id === selectedThreadId
                return (
                  <li key={t.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedThreadId(t.id)}
                      className={`w-full text-left p-3 rounded-lg transition ${
                        isSelected ? 'bg-slate-100' : 'hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span
                          className={`text-sm ${
                            !t.is_read ? 'font-bold text-slate-900' : 'font-medium text-slate-800'
                          }`}
                        >
                          {t.subject}
                        </span>
                        <span className="shrink-0 rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                          {t.category_label}
                        </span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
                        <span>
                          {t.student.name}
                          {t.student.class_label ? ` • ${t.student.class_label}` : ''}
                        </span>
                        <span>{t.is_closed ? 'Closed' : !t.is_read ? 'Unread' : 'Open'}</span>
                      </div>
                      {t.last_message && (
                        <p className="mt-1 truncate text-xs text-slate-600">{t.last_message}</p>
                      )}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>

        {/* Thread detail */}
        <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-5 shadow-sm min-h-[400px] flex flex-col justify-between">
          {!selectedThreadId ? (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              Select a conversation to read and reply.
            </div>
          ) : threadLoading || !activeThread ? (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              Loading conversation...
            </div>
          ) : (
            <>
              <div>
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">{activeThread.subject}</h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {activeThread.student.name}
                      {activeThread.student.class_label ? ` • ${activeThread.student.class_label}` : ''}
                      {' • '}
                      {activeThread.category_label}
                      {' • '}
                      {activeThread.is_closed ? 'Closed' : 'Open'}
                    </p>
                  </div>

                  {!inbox.is_student && (
                    <button
                      type="button"
                      onClick={handleToggleStatus}
                      className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {activeThread.is_closed ? 'Reopen Thread' : 'Close Thread'}
                    </button>
                  )}
                </div>

                <div className="mt-4 space-y-3 max-h-[360px] overflow-y-auto pr-1">
                  {activeThread.messages?.map((m) => (
                    <div
                      key={m.id}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-3"
                    >
                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <span className="font-semibold text-slate-800">{m.sender_name}</span>
                        <span>
                          {m.created_at ? new Date(m.created_at).toLocaleString() : ''}
                        </span>
                      </div>
                      <p className="mt-1.5 whitespace-pre-wrap text-sm text-slate-800">{m.body}</p>
                    </div>
                  ))}
                </div>
              </div>

              {activeThread.is_closed ? (
                <p className="mt-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
                  This conversation is closed.
                </p>
              ) : (
                <form onSubmit={handleSendReply} className="mt-4 border-t border-slate-200 pt-4 flex gap-2">
                  <input
                    type="text"
                    value={replyBody}
                    onChange={(e) => setReplyBody(e.target.value)}
                    placeholder="Write a reply..."
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <button
                    type="submit"
                    disabled={sendingReply || !replyBody.trim()}
                    className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                  >
                    {sendingReply ? 'Sending...' : 'Reply'}
                  </button>
                </form>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}