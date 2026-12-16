import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ArrowLeft } from 'lucide-react'
import Button from '../components/Button'
import { SelectField } from '../components/Field'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'

export default function ClassTeachers() {
  const toast = useToast()
  const { reload } = useAuth()
  const [state, setState] = useState({ data: null, error: null })
  const [version, setVersion] = useState(0)
  const [form, setForm] = useState({ teacher: '', class_arm: '' })
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let current = true
    api('/staff/class-teachers/')
      .then((data) => current && setState({ data, error: null }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ data: null, error: ex.message })
      })
    return () => {
      current = false
    }
  }, [version, reload])

  const { data, error } = state
  const set = (name, value) => setForm((f) => ({ ...f, [name]: value }))

  const picked = data?.teachers.find((t) => String(t.id) === form.teacher)
  const arm = data?.arms.find((a) => String(a.id) === form.class_arm)
  const warnings = []
  if (arm?.teacherName && String(arm.teacherId) !== form.teacher) warnings.push(`${arm.teacherName} will no longer be class teacher of ${arm.label}.`)
  if (picked?.currentArm && picked.currentArm !== arm?.label && arm) warnings.push(`${picked.fullName} will leave ${picked.currentArm}, which will have no class teacher.`)

  async function assign(e) {
    e.preventDefault()
    setBusy(true)
    try {
      const d = await api('/staff/class-teachers/', { method: 'POST', body: { teacher: Number(form.teacher), class_arm: Number(form.class_arm) } })
      const notes = []
      if (d.replaced) notes.push(`${d.replaced} no longer has this class.`)
      if (d.movedFrom) notes.push(`${d.movedFrom} now has no class teacher.`)
      toast.success('Class teacher saved', `${d.teacher} is now the class teacher of ${d.class}. ${notes.join(' ')}`.trim())
      setForm({ teacher: '', class_arm: '' })
      setVersion((v) => v + 1)
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error('Class teacher not saved', ex.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <Link to="/staff" className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
        <ArrowLeft size={16} aria-hidden="true" />
        All staff
      </Link>
      <h1 className="text-4xl font-bold">Class teachers</h1>
      <p className="mt-2 max-w-xl text-muted">Each class has one class teacher, and each class teacher has one class. The class teacher takes the register.</p>

      {error && (
        <p role="alert" className="mt-6 text-alert">
          {error}
        </p>
      )}
      {!data && !error && (
        <p className="mt-6 text-muted" role="status">
          Loading
        </p>
      )}

      {data && (
        <div className="mt-6 grid max-w-5xl gap-6 lg:grid-cols-[1fr_22rem]">
          <ul className="divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
            {data.arms.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                <div>
                  <p className="font-bold">{a.label}</p>
                  {a.teacherName ? (
                    <p>
                      <Link to={`/staff/${a.teacherId}`} className="text-blue underline underline-offset-2">
                        {a.teacherName}
                      </Link>
                    </p>
                  ) : (
                    <p className="text-muted">No class teacher yet</p>
                  )}
                </div>
                <Button as="button" type="button" onClick={() => set('class_arm', String(a.id))}>
                  {a.teacherName ? 'Change' : 'Choose a teacher'}
                </Button>
              </li>
            ))}
          </ul>

          <form onSubmit={assign} className="h-fit space-y-4 rounded-xl border border-rule bg-surface p-5 lg:sticky lg:top-4">
            <h2 className="text-xl font-semibold">Choose a class teacher</h2>
            <SelectField
              name="class_arm"
              label="Class"
              value={form.class_arm}
              onChange={set}
              options={data.arms.map((a) => ({ value: String(a.id), label: a.teacherName ? `${a.label} (${a.teacherName})` : a.label }))}
            />
            <SelectField
              name="teacher"
              label="Teacher"
              value={form.teacher}
              onChange={set}
              options={data.teachers.map((t) => ({ value: String(t.id), label: t.currentArm ? `${t.fullName} (now ${t.currentArm})` : t.fullName }))}
            />
            {warnings.length > 0 && (
              <div role="status" className="rounded-lg border border-alert p-3 text-sm text-alert">
                {warnings.map((w) => (
                  <p key={w}>{w}</p>
                ))}
              </div>
            )}
            <Button as="button" type="submit" variant="primary" disabled={busy || !form.teacher || !form.class_arm} className="disabled:opacity-50">
              {busy ? 'Saving' : 'Save class teacher'}
            </Button>
          </form>
        </div>
      )}
    </div>
  )
}
