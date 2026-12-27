import { useEffect, useState } from 'react'
import { ArrowDown, ArrowLeft, ArrowUp, ArrowUpDown, Plus, Trash2 } from 'lucide-react'
import Button from '../components/Button'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'
import { api } from '../lib/api'

const field = 'mt-1 w-full rounded-lg border border-rule bg-surface px-3 py-2 text-ink'
const blankWeek = () => ({ id: crypto.randomUUID?.() ?? String(Math.random()), topic: '', details: '', objectives: '' })

const PAGE_SIZES = [20, 50, 100]
const COLUMNS = [
  { key: 'subject_name', label: 'Subject' },
  { key: 'class_name', label: 'Class' },
  { key: 'weeks', label: 'Status' },
  { key: 'updated_by', label: 'Last saved by' },
]
const control = 'rounded-lg border border-rule bg-surface px-3 py-2 text-ink'
const pageButton =
  'rounded-lg border border-rule bg-surface px-3 py-1.5 font-bold hover:bg-paper disabled:cursor-not-allowed disabled:opacity-40'
const compare = (a, b) => String(a).localeCompare(String(b), undefined, { numeric: true })

function Status({ item }) {
  return item.written ? (
    <span className="inline-block rounded-full bg-ok/15 px-3 py-1 text-sm font-bold text-ok">
      {item.weeks} {item.weeks === 1 ? 'week' : 'weeks'}
    </span>
  ) : (
    <span className="inline-block rounded-full bg-mark px-3 py-1 text-sm font-bold text-mark-ink">Not written</span>
  )
}

// A table on wider screens; each row becomes a card on a phone.
function SchemeTable({ rows, sort, onSort, onOpen, disabled }) {
  return (
    <div className="mt-4 md:overflow-x-auto md:rounded-xl md:border md:border-rule md:bg-surface">
      <table className="block w-full text-left md:table">
        <thead className="hidden bg-board text-chalk md:table-header-group">
          <tr>
            {COLUMNS.map((c) => {
              const active = sort.key === c.key
              const Icon = !active ? ArrowUpDown : sort.dir === 1 ? ArrowUp : ArrowDown
              return (
                <th key={c.key} scope="col" className="px-4 py-3" aria-sort={active ? (sort.dir === 1 ? 'ascending' : 'descending') : undefined}>
                  <button type="button" onClick={() => onSort(c.key)} className="inline-flex items-center gap-1.5 font-bold">
                    {c.label}
                    <Icon size={15} aria-hidden="true" className={active ? '' : 'opacity-50'} />
                  </button>
                </th>
              )
            })}
            <th scope="col" className="px-4 py-3 text-right">Action</th>
          </tr>
        </thead>
        <tbody className="block space-y-3 md:table-row-group">
          {rows.map((i) => (
            <tr
              key={`${i.class_id}-${i.subject_id}`}
              className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-rule bg-surface p-4 md:table-row md:rounded-none md:border-0 md:border-t md:p-0 md:even:bg-paper md:hover:bg-mark/20"
            >
              <th scope="row" className="w-full text-lg md:w-auto md:px-4 md:py-3 md:text-base">{i.subject_name}</th>
              <td className="text-muted md:px-4 md:py-3 md:text-ink">{i.class_name}</td>
              <td className="md:px-4 md:py-3">
                <Status item={i} />
              </td>
              <td className={`w-full text-sm text-muted md:w-auto md:px-4 md:py-3 ${i.updated_by ? '' : 'hidden md:table-cell'}`}>
                {i.updated_by && <span className="md:hidden">Last saved by </span>}
                {i.updated_by || '—'}
              </td>
              <td className="w-full md:w-auto md:px-4 md:py-2 md:text-right">
                <Button
                  as="button"
                  type="button"
                  variant={i.written ? 'secondary' : 'primary'}
                  className="w-full justify-center whitespace-nowrap disabled:opacity-50 md:w-36"
                  disabled={disabled}
                  onClick={() => onOpen(i)}
                  aria-label={`${i.written ? 'Edit' : 'Create'} scheme for ${i.subject_name}, ${i.class_name}`}
                >
                  {i.written ? 'Edit' : 'Create'}
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Editor({ path, onBack }) {
  const toast = useToast()
  const { reload } = useAuth()
  const [info, setInfo] = useState(null)
  const [error, setError] = useState('')
  const [books, setBooks] = useState('')
  const [weeks, setWeeks] = useState([])
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)

  function fill(data) {
    setInfo(data)
    setBooks(data.recommended_books)
    setWeeks(data.weeks.length ? data.weeks.map((w) => ({ ...blankWeek(), ...w })) : [blankWeek()])
    setDirty(false)
  }

  useEffect(() => {
    let current = true
    api(path)
      .then((data) => current && fill(data))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setError(ex.message)
      })
    return () => {
      current = false
    }
  }, [path, reload])

  // Warns before the tab is closed or refreshed with unsaved typing.
  useEffect(() => {
    if (!dirty) return undefined
    const warn = (e) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  const back = () => {
    if (!dirty || window.confirm('Your changes are not saved. Leave this scheme anyway?')) onBack()
  }

  const change = (id, key, value) => {
    setWeeks((list) => list.map((w) => (w.id === id ? { ...w, [key]: value } : w)))
    setDirty(true)
  }

  const addWeek = () => {
    setWeeks((list) => [...list, blankWeek()])
    setDirty(true)
  }

  const removeWeek = (week, number) => {
    const typed = week.topic || week.details || week.objectives
    if (typed && !window.confirm(`Remove week ${number}? The weeks after it move up.`)) return
    setWeeks((list) => list.filter((w) => w.id !== week.id))
    setDirty(true)
  }

  async function save(e) {
    e.preventDefault()
    setBusy(true)
    try {
      const data = await api(path, {
        method: 'POST',
        body: { version: info.version, recommended_books: books, weeks },
      })
      fill(data)
      toast.success('Scheme saved', `${data.subject_name}, ${data.class_name}: ${data.weeks.length} week(s).`)
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error('Scheme not saved', ex.message)
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm('Delete this whole scheme of work? This cannot be undone.')) return
    try {
      await api(path, { method: 'DELETE' })
      toast.success('Scheme deleted', `${info.subject_name}, ${info.class_name}`)
      onBack()
    } catch (ex) {
      toast.error('Not deleted', ex.message)
    }
  }

  const backButton = (
    <button type="button" onClick={back} className="mb-4 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      All subjects
    </button>
  )

  if (error || !info) {
    return (
      <div>
        {backButton}
        <p className={error ? 'text-alert' : 'text-muted'} role={error ? 'alert' : 'status'}>
          {error || 'Loading scheme'}
        </p>
      </div>
    )
  }

  return (
    <form onSubmit={save} className="max-w-3xl">
      {backButton}
      <h1 className="text-4xl font-bold">
        {info.subject_name}, {info.class_name}
      </h1>
      <p className="mt-1 text-muted">
        {info.term_label}
        {info.updated_by && ` · Last saved by ${info.updated_by}`}
      </p>

      <label className="mt-6 block font-bold">
        Recommended books
        <textarea
          rows={3}
          value={books}
          onChange={(e) => {
            setBooks(e.target.value)
            setDirty(true)
          }}
          placeholder="One book per line, with the author"
          className={`${field} font-normal`}
        />
      </label>

      <ol className="mt-6 space-y-4">
        {weeks.map((w, i) => (
          <li key={w.id} className="rounded-xl border border-rule bg-surface p-5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-xl font-semibold">Week {i + 1}</h2>
              {weeks.length > 1 && (
                <button type="button" onClick={() => removeWeek(w, i + 1)} className="inline-flex items-center gap-1 text-sm font-bold text-alert">
                  <Trash2 size={16} aria-hidden="true" />
                  Remove
                </button>
              )}
            </div>
            <label className="mt-3 block text-sm font-bold">
              Topic
              <input required maxLength={200} value={w.topic} onChange={(e) => change(w.id, 'topic', e.target.value)} className={`${field} font-normal`} />
            </label>
            <label className="mt-3 block text-sm font-bold">
              Sub-topics and activities
              <textarea rows={3} value={w.details} onChange={(e) => change(w.id, 'details', e.target.value)} className={`${field} font-normal`} />
            </label>
            <label className="mt-3 block text-sm font-bold">
              Objectives (optional)
              <textarea rows={2} value={w.objectives} onChange={(e) => change(w.id, 'objectives', e.target.value)} className={`${field} font-normal`} />
            </label>
          </li>
        ))}
      </ol>

      {weeks.length < 20 && (
        <Button as="button" type="button" className="mt-4" onClick={addWeek}>
          <Plus size={18} aria-hidden="true" />
          Add week
        </Button>
      )}

      <div className="sticky bottom-0 mt-4 flex items-center justify-between gap-3 border-t border-rule bg-paper py-3">
        {info.can_delete ? (
          <button type="button" onClick={remove} className="font-bold text-alert underline underline-offset-2">
            Delete scheme
          </button>
        ) : (
          <span />
        )}
        <Button as="button" type="submit" variant="primary" disabled={busy} className="disabled:opacity-50">
          {busy ? 'Saving' : 'Save scheme'}
        </Button>
      </div>
    </form>
  )
}

export default function SchemesPage() {
  const { reload } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [term, setTerm] = useState('')
  const [search, setSearch] = useState('')
  const [classId, setClassId] = useState('')
  const [status, setStatus] = useState('')
  const [sort, setSort] = useState({ key: 'class_name', dir: 1 })
  const [page, setPage] = useState(1)
  const [size, setSize] = useState(PAGE_SIZES[0])
  const [open, setOpen] = useState(null) // the class subject being edited

  useEffect(() => {
    if (open) return undefined // reload the list each time the editor closes
    let current = true
    api(`/academics/schemes/${term ? `?term=${term}` : ''}`)
      .then((d) => {
        if (!current) return
        setData(d)
        setError('')
      })
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setError(ex.message)
      })
    return () => {
      current = false
    }
  }, [term, open, reload])

  if (open) {
    return <Editor path={`/academics/schemes/${data.term_id}/${open.class_id}/${open.subject_id}/`} onBack={() => setOpen(null)} />
  }
  if (error) return <p role="alert" className="text-alert">{error}</p>
  if (!data) return <p role="status" className="text-muted">Loading schemes of work</p>

  // Changing what is listed always goes back to the first page.
  const filter = (setter) => (e) => {
    setter(e.target.value)
    setPage(1)
  }

  const classes = [...new Map(data.items.map((i) => [String(i.class_id), i.class_name]))].sort((a, b) => compare(a[1], b[1]))
  const q = search.trim().toLowerCase()
  const inView = data.items.filter(
    (i) => (!classId || String(i.class_id) === classId) && `${i.class_name} ${i.subject_name}`.toLowerCase().includes(q),
  )
  const written = inView.filter((i) => i.written).length
  const shown = inView
    .filter((i) => !status || i.written === (status === 'written'))
    .sort(
      (a, b) =>
        sort.dir * compare(a[sort.key], b[sort.key]) ||
        compare(a.class_name, b.class_name) ||
        compare(a.subject_name, b.subject_name),
    )
  const pages = Math.max(1, Math.ceil(shown.length / size))
  const current = Math.min(page, pages)
  const start = (current - 1) * size

  const onSort = (key) => {
    setSort((s) => ({ key, dir: s.key === key ? -s.dir : 1 }))
    setPage(1)
  }

  const tabs = [
    ['', 'All', inView.length],
    ['written', 'Written', written],
    ['missing', 'Not written', inView.length - written],
  ]

  return (
    <div>
      <h1 className="text-4xl font-bold">Scheme of work</h1>
      <p className="mt-1 text-muted">
        {data.assigned_only ? 'Only the subjects assigned to you.' : 'All subjects in the school (admin view).'}
      </p>
      {!data.term_id ? (
        <p className="mt-4 text-muted">No term has been set up yet. Add one under Academics first.</p>
      ) : (
        <>
          <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            <select
              aria-label="Term"
              value={term || data.term_id}
              onChange={filter(setTerm)}
              className={control}
            >
              {data.terms.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}
                </option>
              ))}
            </select>
            <select aria-label="Class" value={classId} onChange={filter(setClassId)} className={control}>
              <option value="">All classes</option>
              {classes.map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
            <input type="search" aria-label="Search" value={search} onChange={filter(setSearch)} placeholder="Search subject or class" className={`${control} sm:w-72`} />
          </div>

          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Status">
            {tabs.map(([value, label, count]) => (
              <button
                key={label}
                type="button"
                aria-pressed={status === value}
                onClick={() => {
                  setStatus(value)
                  setPage(1)
                }}
                className={`rounded-full border px-4 py-1.5 font-bold ${status === value ? 'border-board bg-board text-chalk' : 'border-rule bg-surface'}`}
              >
                {label} ({count})
              </button>
            ))}
          </div>

          {shown.length === 0 ? (
            <p className="mt-6 text-muted">
              {data.items.length === 0 ? 'No subjects have been assigned to you yet.' : 'Nothing matches your search or filter.'}
            </p>
          ) : (
            <>
              <SchemeTable
                rows={shown.slice(start, start + size)}
                sort={sort}
                onSort={onSort}
                onOpen={setOpen}
                disabled={Boolean(term) && String(data.term_id) !== term}
              />
              <nav aria-label="Pages" className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm">
                <span aria-live="polite">
                  Showing <strong>{start + 1}–{Math.min(start + size, shown.length)}</strong> of <strong>{shown.length}</strong>
                </span>
                <label className="flex items-center gap-2">
                  Per page
                  <select value={size} onChange={(e) => { setSize(Number(e.target.value)); setPage(1) }} className="rounded-lg border border-rule bg-surface px-2 py-1.5">
                    {PAGE_SIZES.map((n) => (
                      <option key={n} value={n}>
                        {n}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="flex flex-wrap items-center gap-2">
                  <button type="button" className={pageButton} disabled={current === 1} onClick={() => setPage(1)}>First</button>
                  <button type="button" className={pageButton} disabled={current === 1} onClick={() => setPage(current - 1)}>Previous</button>
                  <span>Page {current} of {pages}</span>
                  <button type="button" className={pageButton} disabled={current === pages} onClick={() => setPage(current + 1)}>Next</button>
                  <button type="button" className={pageButton} disabled={current === pages} onClick={() => setPage(pages)}>Last</button>
                </div>
              </nav>
            </>
          )}
        </>
      )}
    </div>
  )
}
