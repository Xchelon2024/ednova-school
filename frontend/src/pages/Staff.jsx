import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ChevronLeft, ChevronRight, Search, UserPlus, Users } from 'lucide-react'
import Avatar from '../components/Avatar'
import Button from '../components/Button'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'

const STATUSES = [
  { value: 'all', label: 'All staff' },
  { value: 'active', label: 'Active only' },
  { value: 'inactive', label: 'Inactive only' },
]

function Chip({ active, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`rounded-full border px-3 py-1 text-sm font-semibold ${
        active ? 'border-mark bg-mark text-mark-ink' : 'border-rule bg-surface text-ink hover:border-muted'
      }`}
    >
      {children}
    </button>
  )
}

export default function Staff() {
  const { reload } = useAuth()
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const department = params.get('department') ?? ''
  const status = params.get('status') ?? 'all'
  const page = Number(params.get('page')) || 1

  const [text, setText] = useState(q)
  const [result, setResult] = useState({ key: '', data: null, error: null })
  const listTop = useRef(null)

  const query = new URLSearchParams()
  if (q) query.set('q', q)
  if (department) query.set('department', department)
  if (status !== 'all') query.set('status', status)
  if (page > 1) query.set('page', String(page))
  const key = query.toString()

  function update(changes, { keepPage = false } = {}) {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    if (!keepPage) next.delete('page')
    setParams(next, { replace: true })
  }

  useEffect(() => {
    if (text === q) return
    const t = setTimeout(() => update({ q: text.trim() }), 300)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text])

  useEffect(() => {
    let current = true
    api(`/staff/${key ? `?${key}` : ''}`)
      .then((data) => current && setResult({ key, data, error: null }))
      .catch((err) => {
        if (!current) return
        if (err.status === 401) reload()
        else setResult((r) => ({ key, data: r.data, error: err.message }))
      })
    return () => {
      current = false
    }
  }, [key, reload])

  const { data, error } = result
  const loading = result.key !== key
  const filtered = Boolean(q || department || status !== 'all')
  const s = data?.summary
  const from = data && data.count ? (data.page - 1) * data.pageSize + 1 : 0
  const to = data ? Math.min(data.page * data.pageSize, data.count) : 0

  function clearAll() {
    setText('')
    setParams({}, { replace: true })
  }

  function goToPage(n) {
    update({ page: n > 1 ? String(n) : '' }, { keepPage: true })
    listTop.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-4xl font-bold">Staff</h1>
          {s && (
            <p className="mt-2 text-muted">
              <span className="tnum font-bold text-ink">{s.total}</span> staff, <span className="tnum">{s.active}</span> active
              {s.inactive > 0 && (
                <>
                  , <span className="tnum">{s.inactive}</span> inactive
                </>
              )}
              .
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-3">
          <Button as={Link} to="/staff/class-teachers">
            <Users size={18} aria-hidden="true" />
            Class teachers
          </Button>
          <Button as={Link} to="/staff/new" variant="primary">
            <UserPlus size={18} aria-hidden="true" />
            Add a staff member
          </Button>
        </div>
      </div>

      <div ref={listTop} className="mt-6 scroll-mt-4 space-y-4">
        <div className="flex flex-wrap gap-3">
          <label className="relative min-w-60 flex-1">
            <span className="sr-only">Search by name, staff number or job title</span>
            <Search size={18} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" aria-hidden="true" />
            <input
              type="search"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Search name, staff number or job title"
              className="w-full rounded-lg border border-rule bg-surface py-2 pr-3 pl-10 text-ink placeholder:text-muted"
            />
          </label>
          <label>
            <span className="sr-only">Show</span>
            <select
              value={status}
              onChange={(e) => update({ status: e.target.value === 'all' ? '' : e.target.value })}
              className="rounded-lg border border-rule bg-surface px-3 py-2 text-ink"
            >
              {STATUSES.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        {data && (data.departments.length > 0 || data.noDepartment > 0) && (
          <div className="flex flex-wrap gap-2" role="group" aria-label="Department">
            <Chip active={!department} onClick={() => update({ department: '' })}>
              All departments
            </Chip>
            {data.departments.map((d) => (
              <Chip key={d.id} active={String(d.id) === department} onClick={() => update({ department: String(d.id) })}>
                {d.name} <span className="tnum opacity-70">{d.count}</span>
              </Chip>
            ))}
            {data.noDepartment > 0 && (
              <Chip active={department === 'none'} onClick={() => update({ department: 'none' })}>
                No department <span className="tnum opacity-70">{data.noDepartment}</span>
              </Chip>
            )}
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="mt-6 rounded-lg border border-alert p-3 text-alert">
          {error}
        </p>
      )}

      <div className={`mt-6 ${loading ? 'opacity-60' : ''}`} aria-busy={loading}>
        {!data && !error && <p className="text-muted" role="status">Loading staff</p>}

        {data && data.results.length === 0 && (
          <div className="rounded-xl border border-rule bg-surface p-8">
            {filtered ? (
              <>
                <p className="text-lg font-semibold">No staff match these filters.</p>
                <p className="mt-1 text-muted">Check the spelling, or remove a filter.</p>
                <Button as="button" type="button" className="mt-4" onClick={clearAll}>
                  Clear all filters
                </Button>
              </>
            ) : (
              <>
                <p className="text-lg font-semibold">No staff have been added yet.</p>
                <Button as={Link} to="/staff/new" variant="primary" className="mt-4">
                  Add the first staff member
                </Button>
              </>
            )}
          </div>
        )}

        {data && data.results.length > 0 && (
          <>
            <p className="mb-2 text-sm text-muted" role="status">
              Showing <span className="tnum">{from}</span> to <span className="tnum">{to}</span> of <span className="tnum">{data.count}</span>
            </p>
            <ul className="divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
              {data.results.map((m) => (
                <li key={m.id}>
                  <Link
                    to={`/staff/${m.id}`}
                    className="grid grid-cols-[auto_1fr] items-center gap-x-3 gap-y-0.5 px-4 py-3 text-ink no-underline hover:bg-paper sm:grid-cols-[auto_minmax(0,2fr)_minmax(0,1.4fr)_minmax(0,1.2fr)]"
                  >
                    <span className="row-span-3 sm:row-span-1">
                      <Avatar name={m.fullName} src={m.passport} />
                    </span>
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-bold">{m.fullName}</span>
                      {!m.active && <span className="rounded border border-alert px-1.5 text-xs font-bold text-alert">Inactive</span>}
                    </span>
                    <span className="text-sm text-muted sm:text-base sm:text-ink">
                      {m.roleLabel}
                      {m.designation && <span className="text-muted"> · {m.designation}</span>}
                    </span>
                    <span className="text-sm text-muted">
                      <span className="tnum">{m.staffId}</span>
                      {m.classTeacherOf && <span className="block font-semibold text-ink">Class teacher: {m.classTeacherOf}</span>}
                      {!m.classTeacherOf && m.subjectCount > 0 && (
                        <span className="block">
                          <span className="tnum">{m.subjectCount}</span> {m.subjectCount === 1 ? 'subject' : 'subjects'}
                        </span>
                      )}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>

            {data.pages > 1 && (
              <nav className="mt-4 flex items-center justify-between gap-3" aria-label="Pages">
                <Button as="button" type="button" disabled={data.page <= 1} onClick={() => goToPage(data.page - 1)} className="disabled:opacity-40">
                  <ChevronLeft size={18} aria-hidden="true" />
                  Previous
                </Button>
                <span className="tnum text-muted">
                  Page {data.page} of {data.pages}
                </span>
                <Button as="button" type="button" disabled={data.page >= data.pages} onClick={() => goToPage(data.page + 1)} className="disabled:opacity-40">
                  Next
                  <ChevronRight size={18} aria-hidden="true" />
                </Button>
              </nav>
            )}
          </>
        )}
      </div>
    </div>
  )
}
