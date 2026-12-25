import { useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { ArrowLeft, CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react'
import Avatar from '../components/Avatar'
import Button from '../components/Button'
import { api } from '../lib/api'
import { STATUS, STATUS_ORDER } from '../lib/attendance'
import { longDate, nextSchoolDay, shortDate, toIso } from '../lib/dates'
import { useAuth } from '../auth/AuthContext'
import { ADMINS } from '../auth/roles'
import { useToast } from '../hooks/toastContext'

function StatusPicker({ student, value, onChange }) {
  return (
    <fieldset className="grid grid-cols-4 gap-1.5 sm:w-96">
      <legend className="sr-only">Attendance for {student.fullName}</legend>
      {STATUS_ORDER.map((key) => {
        const s = STATUS[key]
        const on = value === key
        return (
          <label
            key={key}
            className={`flex cursor-pointer items-center justify-center gap-1 rounded-lg border px-1 py-2 text-sm font-bold has-[:focus-visible]:outline-[3px] has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--focus)] ${
              on ? s.on : 'border-rule bg-surface text-ink hover:border-muted'
            }`}
          >
            <input type="radio" name={`status-${student.id}`} value={key} checked={on} onChange={() => onChange(student.id, key)} className="sr-only" />
            <s.Icon size={14} className="hidden sm:block" aria-hidden="true" />
            {s.label}
          </label>
        )
      })}
    </fieldset>
  )
}

function Body({ data, armId, dirtyRef }) {
  const { reload } = useAuth()
  const toast = useToast()
  const initial = Object.fromEntries(data.students.map((s) => [s.id, { status: s.status, remark: s.remark ?? '' }]))
  const [marks, setMarks] = useState(initial)
  const [saved, setSaved] = useState(JSON.stringify(initial))
  const [openNotes, setOpenNotes] = useState(() => new Set(data.students.filter((s) => s.remark).map((s) => s.id)))
  const [busy, setBusy] = useState(false)

  const list = data.students
  const counts = Object.fromEntries(STATUS_ORDER.map((k) => [k, 0]))
  let unmarked = 0
  for (const s of list) {
    const st = marks[s.id].status
    if (st) counts[st] += 1
    else unmarked += 1
  }
  const dirty = JSON.stringify(marks) !== saved

  // Tell the date buttons whether there are marks that would be lost.
  useEffect(() => {
    dirtyRef.current = dirty
    return () => {
      dirtyRef.current = false
    }
  }, [dirty, dirtyRef])

  const setStatus = (id, status) => {
    setMarks((m) => ({ ...m, [id]: { ...m[id], status } }))
  }
  const setRemark = (id, remark) => setMarks((m) => ({ ...m, [id]: { ...m[id], remark } }))
  const allPresent = () => {
    setMarks((m) => Object.fromEntries(list.map((s) => [s.id, { ...m[s.id], status: 'present' }])))
  }

  async function save() {
    setBusy(true)
    try {
      const d = await api(`/attendance/register/${armId}/`, {
        method: 'POST',
        body: { date: data.date, records: list.filter((s) => marks[s.id].status).map((s) => ({ student: s.id, status: marks[s.id].status, remark: marks[s.id].remark })) },
      })
      setSaved(JSON.stringify(marks))
      const parts = STATUS_ORDER.filter((k) => d.counts[k]).map((k) => `${d.counts[k]} ${STATUS[k].label.toLowerCase()}`)
      toast.success('Register saved', `${data.arm.name}, ${shortDate(data.date)}. ${parts.join(', ')}.${unmarked > 0 ? ` ${unmarked} not marked yet.` : ''}`)
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error('The register was not saved', `${ex.message} Your marks are still on the screen, so press Save register to try again.`)
    } finally {
      setBusy(false)
    }
  }

  if (!data.isSchoolDay) {
    return (
      <p role="status" className="mt-6 max-w-xl rounded-xl border border-rule bg-surface p-5">
        <span className="block text-lg font-bold">No register for this day</span>
        {data.reason} Use the arrows to go to the nearest school day.
      </p>
    )
  }
  if (list.length === 0) {
    return <p className="mt-6 text-muted">There are no active students in this class.</p>
  }

  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-muted">
          {data.saved ? 'This register was saved earlier. You can change it.' : 'Mark every student, then save. You can also save part of the class now and finish later.'}
        </p>
        <Button as="button" type="button" onClick={allPresent}>
          Mark everyone present
        </Button>
      </div>

      <ul className="mt-4 divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
        {list.map((s) => (
          <li key={s.id} className="px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <div className="flex min-w-0 items-center gap-3">
                <Avatar name={s.fullName} src={s.passport} size={36} />
                <div className="min-w-0">
                  <p className="font-bold [overflow-wrap:anywhere]">{s.fullName}</p>
                  <p className="tnum text-sm text-muted">{s.registrationNumber}</p>
                </div>
              </div>
              <StatusPicker student={s} value={marks[s.id].status} onChange={setStatus} />
            </div>
            {openNotes.has(s.id) ? (
              <div className="mt-2">
                <label htmlFor={`note-${s.id}`} className="sr-only">
                  Note for {s.fullName}
                </label>
                <input
                  id={`note-${s.id}`}
                  type="text"
                  maxLength={255}
                  value={marks[s.id].remark}
                  onChange={(e) => setRemark(s.id, e.target.value)}
                  placeholder="Add a note, for example: sent home sick"
                  className="w-full rounded-lg border border-rule bg-surface px-3 py-1.5 text-sm text-ink placeholder:text-muted"
                />
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setOpenNotes((o) => new Set(o).add(s.id))}
                className="mt-1 text-sm font-bold text-blue underline underline-offset-2"
              >
                Add a note<span className="sr-only"> for {s.fullName}</span>
              </button>
            )}
          </li>
        ))}
      </ul>

      <div className="sticky bottom-0 z-10 -mx-4 mt-4 border-t border-rule bg-paper/95 px-4 py-3 backdrop-blur lg:-mx-8 lg:px-8">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <p className="tnum flex flex-wrap gap-x-4 text-sm" aria-live="polite">
            {STATUS_ORDER.map((k) => (
              <span key={k}>
                <span className="font-bold">{counts[k]}</span> {STATUS[k].label.toLowerCase()}
              </span>
            ))}
            {unmarked > 0 && (
              <span className="font-bold text-alert">
                {unmarked} not marked
              </span>
            )}
          </p>
          <Button
            as="button"
            type="button"
            variant="primary"
            disabled={busy || !dirty}
            onClick={save}
            className="ml-auto disabled:opacity-50"
          >
            {busy ? 'Saving' : !dirty ? (unmarked > 0 ? 'Mark a student to save' : 'Saved') : 'Save register'}
          </Button>
        </div>
      </div>
    </div>
  )
}

export default function AttendanceRegister() {
  const { armId } = useParams()
  const { reload, can } = useAuth()
  const admin = can(ADMINS)
  const [params, setParams] = useSearchParams()
  const date = params.get('date') ?? ''
  const key = `${armId}|${date}`
  const [state, setState] = useState({ key: '', data: null, error: null })
  const [today] = useState(() => toIso(new Date()))
  const dirtyRef = useRef(false)

  useEffect(() => {
    let current = true
    api(`/attendance/register/${armId}/${date ? `?date=${date}` : ''}`)
      .then((data) => current && setState({ key, data, error: null }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ key, data: null, error: ex.message })
      })
    return () => {
      current = false
    }
  }, [armId, date, key, reload])

  const back = (
    <Link to={admin ? '/attendance' : '/my-classes'} className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      {admin ? 'Attendance' : 'My classes'}
    </Link>
  )

  // Keep the page on screen while another day loads, so the date picker and your place don't jump.
  const loading = state.key !== key
  const data = state.data && String(state.data.arm.id) === armId ? state.data : null

  if (state.error && !loading) {
    return (
      <div className="max-w-xl">
        {back}
        <h1 className="text-4xl font-bold">Register</h1>
        <p role="alert" className="mt-4 rounded-lg border border-alert p-3 text-alert">{state.error}</p>
      </div>
    )
  }
  if (!data) {
    return (
      <div>
        {back}
        <p className="text-muted" role="status">Loading the register</p>
      </div>
    )
  }

  const bounds = { start: data.term.start, end: data.term.end, nonSchoolDates: data.nonSchoolDates }
  const prev = nextSchoolDay(data.date, -1, bounds)
  const next = nextSchoolDay(data.date, 1, bounds)
  const go = (d) => {
    if (dirtyRef.current && !window.confirm('You have marks that are not saved. Leave this date without saving?')) return
    setParams(d ? { date: d } : {}, { replace: true })
  }

  return (
    <div aria-busy={loading} className={loading ? 'opacity-60' : ''}>
      {back}
      <h1 className="text-4xl font-bold">{data.arm.name} register</h1>
      <p className="mt-2 text-muted">
        {data.classTeacher ? `Class teacher: ${data.classTeacher}. ` : ''}
        {data.term.name}, {data.session}.
      </p>

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Button as="button" type="button" disabled={!prev} onClick={() => go(prev)} aria-label="Previous school day" className="disabled:opacity-40">
          <ChevronLeft size={18} aria-hidden="true" />
        </Button>
        <label className="flex items-center gap-2">
          <CalendarDays size={18} className="text-muted" aria-hidden="true" />
          <span className="sr-only">Date</span>
          <input
            type="date"
            value={data.date}
            min={data.term.start}
            max={data.term.end}
            onChange={(e) => e.target.value && go(e.target.value)}
            className="rounded-lg border border-rule bg-surface px-3 py-2 text-ink"
          />
        </label>
        <Button as="button" type="button" disabled={!next} onClick={() => go(next)} aria-label="Next school day" className="disabled:opacity-40">
          <ChevronRight size={18} aria-hidden="true" />
        </Button>
        {data.date !== today && (
          <Button as="button" type="button" onClick={() => go('')}>
            Today
          </Button>
        )}
      </div>
      <p className="mt-3 text-lg font-semibold">{longDate(data.date)}</p>

      <Body key={`${data.arm.id}|${data.date}`} data={data} armId={armId} dirtyRef={dirtyRef} />
    </div>
  )
}
