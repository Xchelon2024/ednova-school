import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import AttendanceTabs from '../components/AttendanceTabs'
import Button from '../components/Button'
import { api } from '../lib/api'
import StatusBadge from '../components/StatusBadge'
import { longDate, shortDate } from '../lib/dates'
import { useAuth } from '../auth/AuthContext'

const STATUS_FILTERS = [
  { value: '', label: 'All statuses' },
  { value: 'absent', label: 'Absent' },
  { value: 'late', label: 'Late' },
  { value: 'excused', label: 'Excused' },
  { value: 'present', label: 'Present' },
]

function Summary({ rows }) {
  return (
    <ul className="divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
      {rows.map((r) => (
        <li key={r.id} className="grid grid-cols-[4.5rem_1fr] items-center gap-x-4 gap-y-1 px-4 py-3 sm:grid-cols-[5rem_minmax(0,1fr)_minmax(0,16rem)]">
          <span className="font-bold">{r.name}</span>
          {r.total === 0 ? (
            <span className="col-span-1 text-muted sm:col-span-2">No attendance recorded</span>
          ) : (
            <>
              <div className="flex items-center gap-3">
                <div className="h-3 flex-1 overflow-hidden rounded-full bg-paper" role="img" aria-label={`${r.percentage}% present or late`}>
                  <div className="h-full rounded-full bg-blue" style={{ width: `${r.percentage}%` }} />
                </div>
                <span className="tnum w-14 text-right font-bold">{r.percentage}%</span>
              </div>
              <span className="tnum col-start-2 text-sm text-muted sm:col-start-3">
                {r.absent} absent, {r.late} late, {r.excused} excused
              </span>
            </>
          )}
        </li>
      ))}
    </ul>
  )
}

export default function AttendanceHistory() {
  const { reload } = useAuth()
  const [params, setParams] = useSearchParams()
  const armId = params.get('class_arm') ?? ''
  const date = params.get('date') ?? ''
  const status = params.get('status') ?? ''
  const page = Number(params.get('page')) || 1
  const query = new URLSearchParams()
  if (armId) query.set('class_arm', armId)
  if (date) query.set('date', date)
  if (status) query.set('status', status)
  if (page > 1) query.set('page', String(page))
  const key = query.toString()

  const [state, setState] = useState({ key: '', data: null, error: null })

  useEffect(() => {
    let current = true
    api(`/attendance/history/${key ? `?${key}` : ''}`)
      .then((data) => current && setState({ key, data, error: null }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState((s) => ({ key, data: s.data, error: ex.message }))
      })
    return () => {
      current = false
    }
  }, [key, reload])

  const set = (changes, keepPage = false) => {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    if (!keepPage) next.delete('page')
    setParams(next, { replace: true })
  }

  const { data, error } = state
  const loading = state.key !== key
  const filtered = Boolean(armId || date || status)
  const scope = armId && data ? data.arms.find((a) => String(a.id) === armId)?.name : 'all classes'

  return (
    <div>
      <h1 className="text-4xl font-bold">Attendance</h1>
      {data && <p className="mt-2 text-muted">Session {data.session}. Percentages count present and late as attending.</p>}
      <AttendanceTabs />

      <div className="mt-6 flex flex-wrap items-end gap-3">
        <label>
          <span className="mb-1 block text-sm font-semibold">Class</span>
          <select value={armId} onChange={(e) => set({ class_arm: e.target.value })} className="rounded-lg border border-rule bg-surface px-3 py-2 text-ink">
            {(data?.arms.length ?? 2) !== 1 && <option value="">All classes</option>}
            {data?.arms.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="mb-1 block text-sm font-semibold">Date</span>
          <input type="date" value={date} onChange={(e) => set({ date: e.target.value })} className="rounded-lg border border-rule bg-surface px-3 py-2 text-ink" />
        </label>
        <label>
          <span className="mb-1 block text-sm font-semibold">Show</span>
          <select value={status} onChange={(e) => set({ status: e.target.value })} className="rounded-lg border border-rule bg-surface px-3 py-2 text-ink">
            {STATUS_FILTERS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        {filtered && (
          <Button as="button" type="button" onClick={() => setParams({}, { replace: true })}>
            Clear filters
          </Button>
        )}
      </div>

      {error && <p role="alert" className="mt-6 rounded-lg border border-alert p-3 text-alert">{error}</p>}
      {!data && !error && <p className="mt-6 text-muted" role="status">Loading history</p>}

      {data && (
        <div className={`mt-6 space-y-8 ${loading ? 'opacity-60' : ''}`} aria-busy={loading}>
          {data.arms.length === 0 ? (
            <div className="max-w-xl rounded-xl border border-rule bg-surface p-6">
              <p className="text-lg font-semibold">You are not the class teacher of any class yet.</p>
              <p className="mt-1 text-muted">Ask the administrator to assign you a class in Staff.</p>
            </div>
          ) : (
            <>
              <section aria-label="Summary by class">
                <h2 className="mb-2 text-xl font-semibold">{date ? `Summary for ${longDate(date)}` : 'Summary for the session'}</h2>
                <Summary rows={data.summary} />
              </section>

              <section aria-label="Records">
                <h2 className="mb-2 text-xl font-semibold">Records</h2>
                {data.records.length === 0 ? (
                  <p className="rounded-xl border border-rule bg-surface p-5 text-muted">
                    No records for {scope}
                    {date ? ` on ${shortDate(date)}` : ''}
                    {status ? ` marked ${status}` : ''}.
                  </p>
                ) : (
                  <>
                    <p className="mb-2 text-sm text-muted" role="status">
                      <span className="tnum">{data.count}</span> record{data.count === 1 ? '' : 's'}, newest first
                    </p>
                    <ul className="divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
                      {data.records.map((r) => (
                        <li key={r.id} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-0.5 px-4 py-3 sm:grid-cols-[9rem_minmax(0,1.5fr)_5rem_7rem_minmax(0,1fr)] sm:items-center">
                          <span className="tnum text-sm text-muted sm:text-base sm:text-ink">{shortDate(r.date)}</span>
                          <Link to={`/students/${r.studentId}`} className="col-start-1 row-start-2 font-bold text-ink sm:col-start-auto sm:row-start-auto">
                            {r.studentName}
                          </Link>
                          <span className="col-start-1 row-start-3 text-sm text-muted sm:col-start-auto sm:row-start-auto sm:text-base sm:text-ink">{r.className}</span>
                          <span className="col-start-2 row-start-1 justify-self-end sm:col-start-auto sm:row-start-auto sm:justify-self-start">
                            <StatusBadge status={r.status} />
                          </span>
                          <span className="col-span-2 text-sm text-muted sm:col-span-1">{r.remark}</span>
                        </li>
                      ))}
                    </ul>
                    {data.pages > 1 && (
                      <nav className="mt-4 flex items-center justify-between gap-3" aria-label="Pages">
                        <Button as="button" type="button" disabled={data.page <= 1} onClick={() => set({ page: data.page - 1 > 1 ? String(data.page - 1) : '' }, true)} className="disabled:opacity-40">
                          <ChevronLeft size={18} aria-hidden="true" />
                          Previous
                        </Button>
                        <span className="tnum text-muted">
                          Page {data.page} of {data.pages}
                        </span>
                        <Button as="button" type="button" disabled={data.page >= data.pages} onClick={() => set({ page: String(data.page + 1) }, true)} className="disabled:opacity-40">
                          Next
                          <ChevronRight size={18} aria-hidden="true" />
                        </Button>
                      </nav>
                    )}
                  </>
                )}
              </section>
            </>
          )}
        </div>
      )}
    </div>
  )
}
