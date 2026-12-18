import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { ArrowLeft, CheckCircle2, Mail, Pencil, Phone } from 'lucide-react'
import Avatar from '../components/Avatar'
import Button from '../components/Button'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import { ADMINS } from '../auth/roles'

const fmtDate = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })

function ageOn(iso, now) {
  const b = new Date(`${iso}T00:00:00`)
  let age = now.getFullYear() - b.getFullYear()
  if (now.getMonth() < b.getMonth() || (now.getMonth() === b.getMonth() && now.getDate() < b.getDate())) age -= 1
  return age
}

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

export default function StudentProfile() {
  const { id } = useParams()
  const notice = useLocation().state?.notice
  const { can, reload } = useAuth()
  const [now] = useState(() => new Date())
  const [result, setResult] = useState({ id: '', student: null, error: null })

  useEffect(() => {
    let current = true
    api(`/students/${id}/`)
      .then((d) => current && setResult({ id, student: d.student, error: null }))
      .catch((err) => {
        if (!current) return
        if (err.status === 401) reload()
        else setResult({ id, student: null, error: err.status === 404 ? 'not-found' : err.message })
      })
    return () => {
      current = false
    }
  }, [id, reload])

  const back = (
    <Link to="/students" className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      All students
    </Link>
  )

  if (result.id !== id) {
    return (
      <div>
        {back}
        <p className="text-muted" role="status">Loading student</p>
      </div>
    )
  }

  if (result.error) {
    return (
      <div className="max-w-xl">
        {back}
        <h1 className="text-4xl font-bold">{result.error === 'not-found' ? "We couldn't find that student" : "Couldn't load this student"}</h1>
        <p className="mt-3 text-lg">
          {result.error === 'not-found' ? 'They may have been removed, or the link may be wrong.' : result.error}
        </p>
      </div>
    )
  }

  const s = result.student
  const g = s.guardian

  return (
    <div>
      {back}

      {notice && (
        <div role="status" className="mb-6 rounded-xl border border-ok p-4">
          <p className="flex items-center gap-2 font-bold text-ok">
            <CheckCircle2 size={18} aria-hidden="true" />
            {notice.type === 'admitted' ? `${s.fullName} has been admitted` : 'Changes saved'}
          </p>
          {notice.type === 'admitted' && (
            <>
              <p className="mt-1">
                Login name: <span className="tnum font-bold">{notice.loginName}</span>. They log in with the password you set, or the default student password if you left it blank, and are asked to choose their own.
              </p>
              <Button as={Link} to="/students/new" className="mt-3">
                Admit another student
              </Button>
            </>
          )}
        </div>
      )}

      <header className="flex flex-wrap items-center gap-5">
        <Avatar name={s.fullName} src={s.passport} size={88} />
        <div className="min-w-0 flex-1">
          <h1 className="text-4xl font-bold">{s.fullName}</h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-lg">
            <span>
              {s.className} {s.armName}
            </span>
            <span className="tnum text-muted">{s.registrationNumber}</span>
            {s.active ? (
              <span className="rounded border border-ok px-1.5 text-sm font-bold text-ok">Active</span>
            ) : (
              <span className="rounded border border-alert px-1.5 text-sm font-bold text-alert">Inactive</span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {can(ADMINS) && (
            <Button as={Link} to={`/students/${s.id}/edit`} variant="primary">
              <Pencil size={16} aria-hidden="true" />
              Edit details
            </Button>
          )}
          <Button href={`/students/${s.id}/`}>Open in the current version</Button>
        </div>
      </header>

      <div className="mt-8 grid gap-4 lg:grid-cols-2">
        <Section title="Personal details">
          <dl className="divide-y divide-rule">
            <Fact label="Date of birth">
              {fmtDate(s.dateOfBirth)} <span className="tnum font-normal text-muted">(age {ageOn(s.dateOfBirth, now)})</span>
            </Fact>
            <Fact label="Gender">{s.genderLabel}</Fact>
            <Fact label="Religion">{s.religion}</Fact>
            <Fact label="Blood group">{s.bloodGroup}</Fact>
            <Fact label="Genotype">{s.genotype}</Fact>
            <Fact label="State of origin">{s.stateOfOrigin}</Fact>
            <Fact label="Local government">{s.localGovernment}</Fact>
            <Fact label="Home address">{s.address}</Fact>
            <Fact label="Email">{s.email}</Fact>
          </dl>
        </Section>

        <div className="space-y-4">
          <Section title="Guardian">
            <dl className="divide-y divide-rule">
              <Fact label="Name">
                {g.name}
                {g.relationship && <span className="font-normal text-muted"> ({g.relationship})</span>}
              </Fact>
              <Fact label="Phone">
                {g.phone && (
                  <a href={`tel:${g.phone}`} className="tnum inline-flex items-center gap-1.5 text-blue underline underline-offset-2">
                    <Phone size={15} aria-hidden="true" />
                    {g.phone}
                  </a>
                )}
              </Fact>
              <Fact label="Email">
                {g.email && (
                  <a href={`mailto:${g.email}`} className="inline-flex items-center gap-1.5 text-blue underline underline-offset-2 [overflow-wrap:anywhere]">
                    <Mail size={15} aria-hidden="true" />
                    {g.email}
                  </a>
                )}
              </Fact>
              <Fact label="Address">{g.address}</Fact>
            </dl>
          </Section>

          <Section title="School record">
            <dl className="divide-y divide-rule">
              <Fact label="Session">{s.session}</Fact>
              <Fact label="Admitted">{fmtDate(s.admissionDate)}</Fact>
              <Fact label="Admission number">{s.admissionNumber}</Fact>
            </dl>
          </Section>
        </div>

        <Section title={`Subjects (${s.subjects?.length || 0})`} className="lg:col-span-2">
       <Section title={`Subjects (${s.subjects?.length || 0})`} className="lg:col-span-2">
  {!s.subjects?.length ? (
    <p className="text-muted">
      No subjects assigned to this student's class.
    </p>
  ) : (
    <ul className="grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">
      {s.subjects.map((sub) => (
        <li
          key={sub.id}
          className="flex items-baseline justify-between gap-3 border-b border-rule py-2"
        >
          <span className="font-semibold">{sub.name}</span>
          <span className="tnum text-sm text-muted">
            {sub.code}
            {!sub.is_compulsory && ' · optional'}
          </span>
        </li>
      ))}
    </ul>
  )}
</Section>
        </Section>
      </div>
    </div>
  )
}
