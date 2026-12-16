import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { ArrowLeft, BookOpen, CheckCircle2, Mail, Pencil, Phone } from 'lucide-react'
import Avatar from '../components/Avatar'
import Button from '../components/Button'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'

const fmtDate = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })

function Fact({ label, children }) {
  return (
    <div className="py-2.5 sm:grid sm:grid-cols-[10rem_1fr] sm:gap-4">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="font-semibold">{children || <span className="font-normal text-muted">Not recorded</span>}</dd>
    </div>
  )
}

function Section({ title, children, className = '' }) {
  return (
    <section aria-label={title} className={`rounded-xl border border-rule bg-surface p-5 ${className}`}>
      <h2 className="mb-2 text-xl font-semibold">{title}</h2>
      {children}
    </section>
  )
}

// Group the subjects a teacher has by class and arm, so "JSS 1 A: Chemistry, Physics" reads as one line.
function groupAssignments(list) {
  const groups = new Map()
  for (const a of list) {
    const k = `${a.className} ${a.armName}`
    if (!groups.has(k)) groups.set(k, [])
    groups.get(k).push(a)
  }
  return [...groups.entries()]
}

export default function StaffProfile() {
  const { id } = useParams()
  const notice = useLocation().state?.notice
  const { reload } = useAuth()
  const [result, setResult] = useState({ id: '', staff: null, error: null })

  useEffect(() => {
    let current = true
    api(`/staff/${id}/`)
      .then((d) => current && setResult({ id, staff: d.staff, error: null }))
      .catch((err) => {
        if (!current) return
        if (err.status === 401) reload()
        else setResult({ id, staff: null, error: err.status === 404 ? 'not-found' : err.message })
      })
    return () => {
      current = false
    }
  }, [id, reload])

  const back = (
    <Link to="/staff" className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      All staff
    </Link>
  )

  if (result.id !== id) {
    return (
      <div>
        {back}
        <p className="text-muted" role="status">Loading staff member</p>
      </div>
    )
  }
  if (result.error) {
    return (
      <div className="max-w-xl">
        {back}
        <h1 className="text-4xl font-bold">{result.error === 'not-found' ? "We couldn't find that staff member" : "Couldn't load this staff member"}</h1>
        <p className="mt-3 text-lg">{result.error === 'not-found' ? 'They may have been removed, or the link may be wrong.' : result.error}</p>
      </div>
    )
  }

  const s = result.staff
  const groups = groupAssignments(s.assignments)

  return (
    <div>
      {back}

      {notice?.type === 'added' && (
        <div role="status" className="mb-6 rounded-xl border border-ok p-4">
          <p className="flex items-center gap-2 font-bold text-ok">
            <CheckCircle2 size={18} aria-hidden="true" />
            {s.fullName} has been added
          </p>
          <p className="mt-1">
            Login name: <span className="tnum font-bold">{notice.loginName}</span>. They log in with the password you set, or the school's default password if you left it blank, and are asked to choose their own.
          </p>
          <div className="mt-3 flex flex-wrap gap-3">
            <Button as={Link} to={`/staff/${s.id}/subjects`}>
              Give them subjects
            </Button>
            <Button as={Link} to="/staff/new">
              Add another staff member
            </Button>
          </div>
        </div>
      )}

      <header className="flex flex-wrap items-center gap-5">
        <Avatar name={s.fullName} src={s.passport} size={88} />
        <div className="min-w-0 flex-1">
          <h1 className="text-4xl font-bold">{s.fullName}</h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-lg">
            <span>{s.roleLabel}</span>
            <span className="tnum text-muted">{s.staffId}</span>
            {s.active ? (
              <span className="rounded border border-ok px-1.5 text-sm font-bold text-ok">Active</span>
            ) : (
              <span className="rounded border border-alert px-1.5 text-sm font-bold text-alert">Inactive</span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {s.canEdit ? (
            <Button as={Link} to={`/staff/${s.id}/edit`} variant="primary">
              <Pencil size={16} aria-hidden="true" />
              Edit details
            </Button>
          ) : (
            <p className="max-w-xs text-sm text-muted">Only a super administrator can change this account.</p>
          )}
          {s.active && (
            <Button as={Link} to={`/staff/${s.id}/subjects`}>
              <BookOpen size={16} aria-hidden="true" />
              Subjects taught
            </Button>
          )}
        </div>
      </header>

      <div className="mt-8 grid gap-4 lg:grid-cols-2">
        <Section title="Details">
          <dl className="divide-y divide-rule">
            <Fact label="Department">{s.department}</Fact>
            <Fact label="Job title">{s.designation}</Fact>
            <Fact label="Qualification">{s.qualification}</Fact>
            <Fact label="Started">{fmtDate(s.employmentDate)}</Fact>
            <Fact label="Gender">{s.genderLabel}</Fact>
            <Fact label="Phone">
              {s.phone && (
                <a href={`tel:${s.phone}`} className="tnum inline-flex items-center gap-1.5 text-blue underline underline-offset-2">
                  <Phone size={15} aria-hidden="true" />
                  {s.phone}
                </a>
              )}
            </Fact>
            <Fact label="Email">
              {s.email && (
                <a href={`mailto:${s.email}`} className="inline-flex items-center gap-1.5 text-blue underline underline-offset-2 [overflow-wrap:anywhere]">
                  <Mail size={15} aria-hidden="true" />
                  {s.email}
                </a>
              )}
            </Fact>
            <Fact label="Address">{s.address}</Fact>
          </dl>
        </Section>

        <div className="space-y-4">
          <Section title="Class teacher">
            {s.classTeacher ? (
              <p className="text-lg">
                Class teacher of <span className="font-bold">{s.classTeacher.label}</span>.
              </p>
            ) : (
              <p className="text-muted">Not a class teacher.</p>
            )}
            <Button as={Link} to="/staff/class-teachers" className="mt-3">
              Change class teachers
            </Button>
          </Section>

          <Section title={`Subjects taught (${s.subjectCount})`}>
            {groups.length === 0 ? (
              <p className="text-muted">No subjects have been given to this person yet.</p>
            ) : (
              <ul className="divide-y divide-rule">
                {groups.map(([label, items]) => (
                  <li key={label} className="py-2.5">
                    <p className="font-bold">{label}</p>
                    <p className="text-muted">
                      {items.map((a, i) => (
                        <span key={a.id}>
                          {i > 0 && ', '}
                          {a.subject}
                          {!a.active && ' (switched off)'}
                        </span>
                      ))}
                    </p>
                  </li>
                ))}
              </ul>
            )}
            {!s.active && s.assignments.length > 0 && (
              <p className="mt-3 text-sm text-muted">Their subjects are switched off while they are inactive.</p>
            )}
          </Section>
        </div>
      </div>
    </div>
  )
}
