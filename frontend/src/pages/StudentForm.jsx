import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ArrowLeft } from 'lucide-react'
import Avatar from '../components/Avatar'
import Button from '../components/Button'
import { Section, SelectField, TextAreaField, TextField } from '../components/Field'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'

const TEXT_FIELDS = [
  'first_name', 'last_name', 'email', 'password', 'academic_session', 'admission_date', 'academic_class',
  'class_arm', 'date_of_birth', 'gender', 'address', 'state_of_origin', 'local_government', 'blood_group',
  'genotype', 'religion', 'guardian_name', 'guardian_phone', 'guardian_email', 'guardian_address',
  'guardian_relationship',
]

function today() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function blank(options) {
  const current = options.sessions.find((s) => s.isCurrent)
  return Object.fromEntries(
    TEXT_FIELDS.map((k) => [k, k === 'admission_date' ? today() : k === 'academic_session' ? String(current?.id ?? '') : '']),
  )
}

function fromServer(v) {
  return Object.fromEntries(TEXT_FIELDS.map((k) => [k, v[k] == null ? '' : String(v[k])]))
}

function Body({ mode, options, initial, studentId, currentPhoto, studentName }) {
  const navigate = useNavigate()
  const toast = useToast()
  const { reload } = useAuth()
  const [values, setValues] = useState(initial.values)
  const [active, setActive] = useState(initial.active)
  const [photo, setPhoto] = useState(null)
  const [removePhoto, setRemovePhoto] = useState(false)
  const [errors, setErrors] = useState({})
  const [failure, setFailure] = useState('')
  const [saving, setSaving] = useState(false)
  const editing = mode === 'edit'

  const set = (name, value) => {
    setValues((v) => (name === 'academic_class' ? { ...v, academic_class: value, class_arm: '' } : { ...v, [name]: value }))
    setErrors((e) => (e[name] ? { ...e, [name]: undefined } : e))
  }
  const err = (name) => errors[name]?.[0]
  const arms = options.classes.find((c) => String(c.id) === values.academic_class)?.arms ?? []
  const fieldProps = (name) => ({ name, value: values[name], onChange: set, error: err(name) })

  async function submit(e) {
    e.preventDefault()
    setSaving(true)
    setFailure('')
    const body = new FormData()
    for (const k of TEXT_FIELDS) if (!(editing && k === 'password')) body.append(k, values[k])
    if (editing) body.append('active', active ? 'true' : 'false')
    if (photo) body.append('passport', photo)
    if (removePhoto && !photo) body.append('passport-clear', 'on')
    try {
      const path = editing ? `/students/${studentId}/update/` : '/students/admit/'
      const data = await api(path, { method: 'POST', body })
      toast.success(
        editing ? 'Changes saved' : 'Student admitted',
        editing ? `${data.student.fullName}'s details were updated.` : `${data.student.fullName} has been admitted. Login name: ${data.student.loginName}.`,
      )
      navigate(`/students/${data.student.id}`, {
        state: { notice: editing ? { type: 'saved' } : { type: 'admitted', loginName: data.student.loginName } },
      })
    } catch (ex) {
      if (ex.status === 401) return reload()
      setSaving(false)
      setFailure(ex.message)
      const n = ex.errors ? Object.values(ex.errors).filter(Boolean).length : 0
      toast.error(editing ? 'Changes not saved' : 'Student not admitted', n > 1 ? `${n} things need fixing. They are marked in red on the form.` : ex.message)
      if (ex.errors) {
        setErrors(ex.errors)
        // focus the first problem as it appears on the page, not in the order the server listed them
        const first = [...TEXT_FIELDS, 'passport'].find((k) => ex.errors[k]?.length && document.getElementById(k))
        if (first) setTimeout(() => document.getElementById(first)?.focus(), 0)
      }
    }
  }

  const count = Object.values(errors).filter(Boolean).length

  return (
    <form onSubmit={submit} noValidate className="mt-6 max-w-3xl space-y-5">
      {failure && (
        <div role="alert" className="rounded-lg border border-alert p-3 text-alert">
          <p className="font-bold">{count > 1 ? `${count} things need fixing` : failure}</p>
          {count > 1 && <p>Each one is marked below.</p>}
          {errors._form?.map((m) => (
            <p key={m}>{m}</p>
          ))}
        </div>
      )}

      <Section title="Student">
        <TextField {...fieldProps('first_name')} label="First name" autoComplete="off" />
        <TextField {...fieldProps('last_name')} label="Last name" autoComplete="off" />
        <TextField {...fieldProps('email')} label="Email" type="email" autoComplete="off" className="sm:col-span-2" />
        {!editing && (
          <TextField
            {...fieldProps('password')}
            label="Password"
            type="password"
            optional
            autoComplete="new-password"
            hint="Leave blank to use the school's default student password. The student is asked to choose their own after logging in."
            className="sm:col-span-2"
          />
        )}
      </Section>

      <Section title="Class">
        <SelectField {...fieldProps('academic_session')} label="Session" options={options.sessions.map((s) => ({ value: String(s.id), label: s.name }))} />
        <TextField {...fieldProps('admission_date')} label="Admission date" type="date" />
        <SelectField {...fieldProps('academic_class')} label="Class" options={options.classes.map((c) => ({ value: String(c.id), label: c.name }))} />
        <SelectField
          {...fieldProps('class_arm')}
          label="Arm"
          placeholder={values.academic_class ? 'Choose one' : 'Choose a class first'}
          options={arms.map((a) => ({ value: String(a.id), label: a.name }))}
        />
      </Section>

      <Section title="Personal details">
        <TextField {...fieldProps('date_of_birth')} label="Date of birth" type="date" />
        <SelectField {...fieldProps('gender')} label="Gender" options={options.genders} />
        <SelectField {...fieldProps('religion')} label="Religion" optional options={options.religions} />
        <SelectField {...fieldProps('blood_group')} label="Blood group" optional options={options.bloodGroups} />
        <SelectField {...fieldProps('genotype')} label="Genotype" optional options={options.genotypes} />
        <TextField {...fieldProps('state_of_origin')} label="State of origin" optional />
        <TextField {...fieldProps('local_government')} label="Local government" optional />
        <TextAreaField {...fieldProps('address')} label="Home address" className="sm:col-span-2" />
        <div className="sm:col-span-2">
          <label htmlFor="passport" className="mb-1 block font-semibold">
            Passport photo <span className="ml-1.5 text-sm font-normal text-muted">optional</span>
          </label>
          <div className="flex flex-wrap items-center gap-4">
            {editing && !removePhoto && !photo && <Avatar name={studentName} src={currentPhoto} size={56} />}
            <input
              id="passport"
              type="file"
              accept="image/*"
              onChange={(e) => setPhoto(e.target.files[0] ?? null)}
              aria-invalid={Boolean(err('passport'))}
              aria-describedby={err('passport') ? 'passport-error' : undefined}
              className="max-w-full text-sm"
            />
          </div>
          {err('passport') && (
            <p id="passport-error" className="mt-1 text-sm font-bold text-alert">
              {err('passport')}
            </p>
          )}
          {editing && currentPhoto && !photo && (
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input type="checkbox" checked={removePhoto} onChange={(e) => setRemovePhoto(e.target.checked)} />
              Remove the current photo
            </label>
          )}
        </div>
      </Section>

      <Section title="Guardian">
        <TextField {...fieldProps('guardian_name')} label="Name" />
        <SelectField {...fieldProps('guardian_relationship')} label="Relationship" options={options.relationships} />
        <TextField {...fieldProps('guardian_phone')} label="Phone number" type="tel" inputMode="tel" />
        <TextField {...fieldProps('guardian_email')} label="Email" type="email" optional />
        <TextAreaField {...fieldProps('guardian_address')} label="Address" optional className="sm:col-span-2" rows={2} />
      </Section>

      {editing && (
        <Section title="Status">
          <label className="flex items-start gap-3 sm:col-span-2">
            <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} className="mt-1.5 size-4" />
            <span>
              <span className="font-semibold">This student is active</span>
              <span className="block text-sm text-muted">Untick this when the student has left the school. Their records are kept.</span>
            </span>
          </label>
        </Section>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <Button as="button" type="submit" variant="primary" disabled={saving} className="disabled:opacity-60">
          {saving ? 'Saving' : editing ? 'Save changes' : 'Admit student'}
        </Button>
        <Link to={editing ? `/students/${studentId}` : '/students'} className="font-bold text-blue underline underline-offset-2">
          Cancel
        </Link>
      </div>
    </form>
  )
}

export default function StudentForm({ mode }) {
  const { id } = useParams()
  const { reload } = useAuth()
  const editing = mode === 'edit'
  const [state, setState] = useState({ key: '', options: null, student: null, error: null })
  const key = editing ? `edit-${id}` : 'new'

  useEffect(() => {
    let current = true
    Promise.all([api('/students/form-options/'), editing ? api(`/students/${id}/form/`) : null])
      .then(([options, student]) => current && setState({ key, options, student, error: null }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ key, options: null, student: null, error: ex.status === 404 ? 'We couldn’t find that student.' : ex.message })
      })
    return () => {
      current = false
    }
  }, [key, editing, id, reload])

  const back = (
    <Link to={editing ? `/students/${id}` : '/students'} className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      {editing ? 'Back to profile' : 'All students'}
    </Link>
  )

  if (state.key !== key) {
    return (
      <div>
        {back}
        <p className="text-muted" role="status">Loading the form</p>
      </div>
    )
  }
  if (state.error) {
    return (
      <div className="max-w-xl">
        {back}
        <h1 className="text-4xl font-bold">{editing ? 'Edit student' : 'Admit a student'}</h1>
        <p role="alert" className="mt-4 text-alert">{state.error}</p>
      </div>
    )
  }

  const initial = editing
    ? { values: fromServer(state.student.values), active: state.student.values.active }
    : { values: blank(state.options), active: true }

  return (
    <div>
      {back}
      <h1 className="text-4xl font-bold">{editing ? `Edit ${state.student.fullName}` : 'Admit a student'}</h1>
      {editing ? (
        <p className="tnum mt-2 text-muted">{state.student.registrationNumber}</p>
      ) : (
        <p className="mt-2 max-w-xl text-muted">
          A registration number and login are created for the student, and they are signed up for all the subjects in their class.
        </p>
      )}
      <Body
        key={key}
        mode={mode}
        options={state.options}
        initial={initial}
        studentId={id}
        currentPhoto={state.student?.passport}
        studentName={state.student?.fullName ?? ''}
      />
    </div>
  )
}
