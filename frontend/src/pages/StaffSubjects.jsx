import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ArrowLeft, ChevronDown } from 'lucide-react'
import Button from '../components/Button'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'

function Body({ id, data, onSaved, open, setOpen }) {
  const toast = useToast()
  const { reload } = useAuth()
  const initial = data.slots.filter((s) => s.mine).map((s) => s.key)
  const [picked, setPicked] = useState(() => new Set(initial))
  const [saved, setSaved] = useState(() => new Set(initial))
  const [busy, setBusy] = useState(false)

  const dirty = picked.size !== saved.size || [...picked].some((k) => !saved.has(k))
  const taking = data.slots.filter((s) => picked.has(s.key) && s.otherTeacher)

  // Group by class, then by subject, with one switch per arm.
  const classes = []
  for (const s of data.slots) {
    let c = classes.find((x) => x.id === s.classId)
    if (!c) classes.push((c = { id: s.classId, name: s.className, subjects: [] }))
    let sub = c.subjects.find((x) => x.name === s.subject)
    if (!sub) c.subjects.push((sub = { name: s.subject, arms: [] }))
    sub.arms.push(s)
  }

  const toggle = (key) =>
    setPicked((p) => {
      const n = new Set(p)
      if (n.has(key)) n.delete(key)
      else n.add(key)
      return n
    })

  // With only one class there is nothing to tidy away, so show it.
  const isOpen = (classId) => classes.length === 1 || open.has(classId)
  const allOpen = classes.every((c) => isOpen(c.id))

  const toggleClass = (classId) =>
    setOpen((o) => {
      const n = new Set(o)
      if (n.has(classId)) n.delete(classId)
      else n.add(classId)
      return n
    })

  async function save() {
    setBusy(true)
    try {
      const d = await api(`/staff/${id}/subjects/`, { method: 'POST', body: { slots: [...picked] } })
      setSaved(new Set(picked))
      onSaved()
      toast.success(
        'Subjects saved',
        `${data.teacher.fullName} now teaches ${d.saved} ${d.saved === 1 ? 'class subject' : 'class subjects'}.` +
          (d.reassigned.length ? ` Taken over: ${d.reassigned.join('; ')}.` : ''),
      )
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error('Subjects not saved', `${ex.message} Your choices are still on the screen, so press Save to try again.`)
    } finally {
      setBusy(false)
    }
  }

  if (classes.length === 0) {
    return <p className="mt-6 text-muted">No class subjects have been set up yet. Add them under Academics first.</p>
  }

  return (
    <div className="mt-6 max-w-4xl">
      <p className="max-w-xl text-muted">
        Press the arms this person teaches for each subject. A button with a name under it is already taught by someone else. Pressing it moves that subject to {data.teacher.fullName}.
      </p>

      {classes.length > 1 && (
        <div className="mt-5 flex justify-end">
          <button
            type="button"
            onClick={() => setOpen(allOpen ? new Set() : new Set(classes.map((c) => c.id)))}
            className="font-bold text-blue underline underline-offset-2"
          >
            {allOpen ? 'Close all classes' : 'Open all classes'}
          </button>
        </div>
      )}

      <div className="mt-3 space-y-3">
        {classes.map((c) => {
          const expanded = isOpen(c.id)
          const slots = c.subjects.flatMap((sub) => sub.arms)
          const chosen = slots.filter((a) => picked.has(a.key))
          const takenCount = chosen.filter((a) => a.otherTeacher).length
          const summary = c.subjects
            .map((sub) => {
              const arms = sub.arms.filter((a) => picked.has(a.key)).map((a) => a.armName)
              return arms.length ? `${sub.name} (${arms.join(', ')})` : null
            })
            .filter(Boolean)
            .join(', ')

          return (
            <section key={c.id} aria-label={c.name} className="rounded-xl border border-rule bg-surface">
              <h2>
                <button
                  type="button"
                  onClick={() => toggleClass(c.id)}
                  aria-expanded={expanded}
                  aria-controls={`class-${c.id}`}
                  className="flex w-full cursor-pointer items-center gap-4 rounded-xl p-5 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue"
                >
                  <span className="min-w-0 flex-1">
                    <span className="block text-xl font-semibold">{c.name}</span>
                    <span className="block text-sm text-muted">{summary || 'Nothing selected'}</span>
                    {takenCount > 0 && (
                      <span className="block text-sm font-bold text-alert">{takenCount} taken from other teachers</span>
                    )}
                  </span>
                  {chosen.length > 0 && (
                    <span className="tnum shrink-0 rounded-full bg-mark px-3 py-1 text-sm font-bold text-mark-ink">
                      {chosen.length} selected
                    </span>
                  )}
                  <ChevronDown size={20} aria-hidden="true" className={`shrink-0 transition-transform ${expanded ? 'rotate-180' : ''}`} />
                </button>
              </h2>
              <div id={`class-${c.id}`} hidden={!expanded} className="border-t border-rule px-5 pb-2">
              <ul className="divide-y divide-rule">
                {c.subjects.map((sub) => (
                  <li key={sub.name} className="flex flex-wrap items-start gap-x-4 gap-y-2 py-3 sm:flex-nowrap">
                    <span className="w-44 shrink-0 pt-1.5 font-semibold">{sub.name}</span>
                    <div className="flex flex-wrap gap-2">
                      {sub.arms.map((a) => {
                        const on = picked.has(a.key)
                        return (
                          <label
                            key={a.key}
                            className={`cursor-pointer rounded-lg border px-3 py-1.5 text-center font-bold has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-blue ${
                              on
                                ? 'border-mark bg-mark text-mark-ink'
                                : a.otherTeacher
                                  ? 'border-dashed border-muted bg-surface text-ink'
                                  : 'border-rule bg-surface text-ink hover:border-muted'
                            }`}
                          >
                            <input type="checkbox" checked={on} onChange={() => toggle(a.key)} className="sr-only" />
                            Arm {a.armName}
                            {a.otherTeacher && !on && <span className="block text-xs font-normal text-muted">{a.otherTeacher}</span>}
                            {a.otherTeacher && on && <span className="block text-xs font-normal">from {a.otherTeacher}</span>}
                          </label>
                        )
                      })}
                    </div>
                  </li>
                ))}
              </ul>
              </div>
            </section>
          )
        })}
      </div>

      <div className="sticky bottom-0 z-10 -mx-4 mt-4 border-t border-rule bg-paper/95 px-4 py-3 backdrop-blur lg:-mx-8 lg:px-8">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <p className="tnum text-sm" aria-live="polite">
            <span className="font-bold">{picked.size}</span> selected
            {taking.length > 0 && <span className="ml-3 font-bold text-alert">{taking.length} taken from other teachers</span>}
          </p>
          <Button as="button" type="button" variant="primary" disabled={busy || !dirty} onClick={save} className="ml-auto disabled:opacity-50">
            {busy ? 'Saving' : dirty ? 'Save subjects' : 'Saved'}
          </Button>
        </div>
      </div>
    </div>
  )
}

export default function StaffSubjects() {
  const { id } = useParams()
  const { reload } = useAuth()
  const [state, setState] = useState({ key: '', data: null, error: null, stamp: 0 })
  const [version, setVersion] = useState(0)
  // Kept here so open classes stay open when Body reloads after a save.
  const [open, setOpen] = useState(() => new Set())

  useEffect(() => {
    let current = true
    api(`/staff/${id}/subjects/`)
      .then((data) => current && setState({ key: id, data, error: null, stamp: version }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ key: id, data: null, error: ex.status === 404 ? 'We couldn’t find that staff member.' : ex.message })
      })
    return () => {
      current = false
    }
  }, [id, version, reload])

  const back = (
    <Link to={`/staff/${id}`} className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      Back to profile
    </Link>
  )

  if (state.key !== id) {
    return (
      <div>
        {back}
        <p className="text-muted" role="status">Loading subjects</p>
      </div>
    )
  }
  if (state.error) {
    return (
      <div className="max-w-xl">
        {back}
        <h1 className="text-4xl font-bold">Subjects taught</h1>
        <p role="alert" className="mt-4 text-alert">{state.error}</p>
      </div>
    )
  }

  return (
    <div>
      {back}
      <h1 className="text-4xl font-bold">Subjects taught by {state.data.teacher.fullName}</h1>
      {!state.data.teacher.active ? (
        <p role="status" className="mt-4 max-w-xl rounded-xl border border-alert p-4 text-alert">
          This person is inactive, so they cannot be given subjects. Make them active first.
        </p>
      ) : (
        <Body key={`${id}-${state.stamp}`} id={id} data={state.data} onSaved={() => setVersion((v) => v + 1)} open={open} setOpen={setOpen} />
      )}
    </div>
  )
}