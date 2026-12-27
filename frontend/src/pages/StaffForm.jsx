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
  'first_name', 'last_name', 'email', 'password', 'role', 'department', 'designation', 'qualification',
  'gender', 'employment_date', 'phone', 'address',
]

function today() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

const blank = () => Object.fromEntries(TEXT_FIELDS.map((k) => [k, k === 'employment_date' ? today() : '']))
const fromServer = (v) => Object.fromEntries(TEXT_FIELDS.map((k) => [k, v[k] == null ? '' : String(v[k])]))

function Body({ mode, options, initial, staffId, currentPhoto, staffName, roleLabel }) {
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
    setValues((v) => ({ ...v, [name]: value }))
    setErrors((e) => (e[name] ? { ...e, [name]: undefined } : e))
  }
  const err = (name) => errors[name]?.[0]
  const fieldProps = (name) => ({ name, value: values[name], onChange: set, error: err(name) })

  async function submit(e) {
    e.preventDefault()
    setSaving(true)
    setFailure('')
    const body = new FormData()
    for (const k of TEXT_FIELDS) if (!(editing && k === 'role')) body.append(k, values[k])
    if (editing) body.append('active', active ? 'true' : 'false')
    if (photo) body.append('passport', photo)
    if (removePhoto && !photo) body.append('passport-clear', 'on')
    try {
      const data = await api(editing ? `/staff/${staffId}/update/` : '/staff/admit/', { method: 'POST', body })
      const name = data.staff.fullName
      if (editing) {
        toast.success(
          data.deactivated ? `${name} is now inactive` : data.activated ? `${name} is active again` : 'Changes saved',
          data.deactivated
            ? 'Their subjects have been switched off. Their records are kept.'
            : data.activated
              ? 'You can give them subjects again.'
              : values.password
                ? `${name}'s details were updated and the new password now works.`
                : `${name}'s details were updated. The password was not changed.`,
        )
        navigate(`/staff/${data.staff.id}`)
      } else {
        toast.success('Staff member added', `${name} can now log in as ${data.staff.loginName}.`)
        navigate(`/staff/${data.staff.id}`, { state: { notice: { type: 'added', loginName: data.staff.loginName } } })
      }
    } catch (ex) {
      if (ex.status === 401) return reload()
      setSaving(false)
      setFailure(ex.message)
      const n = ex.errors ? Object.values(ex.errors).filter(Boolean).length : 0
      const passwordProblem = ex.errors?.password?.join(' ')
      toast.error(
        editing ? 'Changes not saved' : 'Staff member not added',
        passwordProblem
          ? `${editing ? 'The password was NOT changed. ' : ''}${passwordProblem}`
          : n > 1
            ? `${n} things need fixing. They are marked in red on the form.`
            : ex.message,
      )
      if (ex.errors) {
        setErrors(ex.errors)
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

      <Section title="Who they are">
        <TextField {...fieldProps('first_name')} label="First name" autoComplete="off" />
        <TextField {...fieldProps('last_name')} label="Last name" autoComplete="off" />
        <SelectField {...fieldProps('gender')} label="Gender" options={options.genders} />
        <TextField {...fieldProps('phone')} label="Phone number" type="tel" inputMode="tel" />
        <TextField {...fieldProps('email')} label="Email" type="email" autoComplete="off" className="sm:col-span-2" />
        <TextAreaField {...fieldProps('address')} label="Home address" className="sm:col-span-2" rows={2} />
        <div className="sm:col-span-2">
          <label htmlFor="passport" className="mb-1 block font-semibold">
            Passport photo <span className="ml-1.5 text-sm font-normal text-muted">optional</span>
          </label>
          <div className="flex flex-wrap items-center gap-4">
            {editing && !removePhoto && !photo && <Avatar name={staffName} src={currentPhoto} size={56} />}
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

      <Section title="Job">
        {editing ? (
          <div>
            <p className="mb-1 font-semibold">Role</p>
            <p className="rounded-lg border border-rule bg-paper px-3 py-2">{roleLabel}</p>
            <p className="mt-1 text-sm text-muted">A role cannot be changed here.</p>
          </div>
        ) : (
          <SelectField {...fieldProps('role')} label="Role" options={options.roles} hint="This decides what they can see and do after logging in." />
        )}
        <SelectField {...fieldProps('department')} label="Department" optional options={options.departments} />
        <TextField {...fieldProps('designation')} label="Job title" optional hint="For example Head of Science" />
        <TextField {...fieldProps('qualification')} label="Qualification" optional hint="For example B.Ed Chemistry" />
        <TextField {...fieldProps('employment_date')} label="Start date" type="date" />
      </Section>

      <Section title={editing ? 'Password' : 'Login'}>
        <TextField
          {...fieldProps('password')}
          label={editing ? 'New password' : 'Password'}
          type="password"
          optional
          autoComplete="new-password"
          hint={
            editing
              ? 'Leave blank to keep the current password. Fill this in only to reset it.'
              : "Leave blank to use the school's default password for their role. They are asked to choose their own after logging in."
          }
          className="sm:col-span-2"
        />
      </Section>

      {editing && (
        <Section title="Status">
          <label className="flex items-start gap-3 sm:col-span-2">
            <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} className="mt-1.5 size-4" />
            <span>
              <span className="font-semibold">This person is active</span>
              <span className="block text-sm text-muted">
                Untick this when they have left the school. Their subjects are switched off and their records are kept.
              </span>
            </span>
          </label>
        </Section>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <Button as="button" type="submit" variant="primary" disabled={saving} className="disabled:opacity-60">
          {saving ? 'Saving' : editing ? 'Save changes' : 'Add staff member'}
        </Button>
        <Link to={editing ? `/staff/${staffId}` : '/staff'} className="font-bold text-blue underline underline-offset-2">
          Cancel
        </Link>
      </div>
    </form>
  )
}

export default function StaffForm({ mode }) {
  const { id } = useParams()
  const { reload } = useAuth()
  const editing = mode === 'edit'
  const [state, setState] = useState({ key: '', options: null, staff: null, error: null })
  const key = editing ? `edit-${id}` : 'new'

  useEffect(() => {
    let current = true
    Promise.all([api('/staff/options/'), editing ? api(`/staff/${id}/form/`) : null])
      .then(([options, staff]) => current && setState({ key, options, staff, error: null }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ key, options: null, staff: null, error: ex.status === 404 ? 'We couldn’t find that staff member.' : ex.message })
      })
    return () => {
      current = false
    }
  }, [key, editing, id, reload])

  const back = (
    <Link to={editing ? `/staff/${id}` : '/staff'} className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      {editing ? 'Back to profile' : 'All staff'}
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
        <h1 className="text-4xl font-bold">{editing ? 'Edit staff member' : 'Add a staff member'}</h1>
        <p role="alert" className="mt-4 text-alert">{state.error}</p>
      </div>
    )
  }

  const initial = editing ? { values: fromServer(state.staff.values), active: state.staff.values.active } : { values: blank(), active: true }

  return (
    <div>
      {back}
      <h1 className="text-4xl font-bold">{editing ? `Edit ${state.staff.fullName}` : 'Add a staff member'}</h1>
      {editing ? (
        <p className="tnum mt-2 text-muted">{state.staff.staffId}</p>
      ) : (
        <p className="mt-2 max-w-xl text-muted">A staff number and a login are created for them automatically.</p>
      )}
      <Body
        key={key}
        mode={mode}
        options={state.options}
        initial={initial}
        staffId={id}
        currentPhoto={state.staff?.passport}
        staffName={state.staff?.fullName ?? ''}
        roleLabel={state.staff?.role ?? ''}
      />
    </div>
  )
}
