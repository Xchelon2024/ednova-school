import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ClipboardCheck, GraduationCap } from 'lucide-react'
import Avatar from '../components/Avatar'
import Button from '../components/Button'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'

function Figure({ value, label }) {
  return (
    <div>
      <p className="tnum font-display text-4xl leading-none font-bold">{value}</p>
      <p className="mt-1 opacity-80">{label}</p>
    </div>
  )
}

export default function MyClasses() {
  const { reload } = useAuth()
  const [state, setState] = useState({ data: null, error: null })

  useEffect(() => {
    let current = true
    api('/staff/me/')
      .then((data) => current && setState({ data, error: null }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ data: null, error: ex.message })
      })
    return () => {
      current = false
    }
  }, [reload])

  const { data, error } = state
  if (error) {
    return (
      <div className="max-w-xl">
        <h1 className="text-4xl font-bold">My classes</h1>
        <p role="alert" className="mt-4 text-lg">{error}</p>
      </div>
    )
  }
  if (!data) return <p className="text-muted" role="status">Loading your classes</p>

  const ct = data.classTeacher
  const groups = new Map()
  for (const a of data.assignments) {
    const k = `${a.className} ${a.armName}`
    groups.set(k, [...(groups.get(k) ?? []), a.subject])
  }

  return (
    <div>
      <header className="flex flex-wrap items-center gap-4">
        <Avatar name={data.staff.fullName} src={data.staff.passport} size={64} />
        <div>
          <h1 className="text-4xl font-bold">My classes</h1>
          <p className="mt-1 text-muted">
            {data.staff.fullName}
            {data.staff.designation && ` · ${data.staff.designation}`}
          </p>
        </div>
      </header>

      <div className="mt-8 grid gap-4 lg:grid-cols-2">
        <section aria-label="My class" className="rounded-xl bg-board p-6 text-chalk">
          <h2 className="text-lg font-semibold">My class</h2>
          {ct ? (
            <>
              <p className="mt-2 font-display text-4xl font-bold">{ct.label}</p>
              <div className="mt-5 flex flex-wrap gap-x-8 gap-y-3">
                <Figure value={ct.students} label="students" />
                <Figure value={ct.boys} label="boys" />
                <Figure value={ct.girls} label="girls" />
              </div>
              <p className="mt-5 text-lg" role="status">
                {!ct.schoolDay ? (
                  <span className="font-bold">No register today. {ct.noRegisterReason}</span>
                ) : ct.markedToday ? (
                  <>
                    Today's register is saved: <span className="tnum font-bold">{ct.presentToday}%</span> present.
                  </>
                ) : (
                  <span className="font-bold">Today's register has not been taken yet.</span>
                )}
              </p>
              <div className="mt-5 flex flex-wrap gap-3">
                <Button as={Link} to={`/attendance/class/${ct.armId}`} variant="secondary">
                  <ClipboardCheck size={18} aria-hidden="true" />
                  {ct.markedToday || !ct.schoolDay ? 'Open the register' : 'Take today’s register'}
                </Button>
                <Button as={Link} to={`/students?class=${ct.classId}&arm=${ct.armId}`} variant="secondary">
                  <GraduationCap size={18} aria-hidden="true" />
                  See my students
                </Button>
                <Button as={Link} to="/attendance/history" variant="secondary">
                  Past registers
                </Button>
              </div>
            </>
          ) : (
            <p className="mt-3 text-lg opacity-90">You are not a class teacher. If this is wrong, ask the school office.</p>
          )}
        </section>

        <section aria-label="Subjects I teach" className="rounded-xl border border-rule bg-surface p-6">
          <h2 className="text-lg font-semibold">Subjects I teach</h2>
          {groups.size === 0 ? (
            <p className="mt-3 text-lg text-muted">No subjects have been given to you yet. Ask the school office.</p>
          ) : (
            <>
              <p className="mt-1 text-muted">
                <span className="tnum font-bold text-ink">{data.subjectCount}</span> {data.subjectCount === 1 ? 'subject' : 'subjects'} in{' '}
                <span className="tnum font-bold text-ink">{data.classCount}</span> {data.classCount === 1 ? 'class' : 'classes'}
              </p>
              <ul className="mt-3 divide-y divide-rule">
                {[...groups.entries()].map(([label, subjects]) => (
                  <li key={label} className="py-2.5">
                    <p className="font-bold">{label}</p>
                    <p className="text-muted">{subjects.join(', ')}</p>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      </div>
    </div>
  )
}
