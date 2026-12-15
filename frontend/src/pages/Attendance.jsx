import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { CheckCircle2 } from 'lucide-react'
import AttendanceTabs from '../components/AttendanceTabs'
import { api } from '../lib/api'
import { longDate } from '../lib/dates'
import { useAuth } from '../auth/AuthContext'

function ClassCard({ c, date }) {
  const done = c.students > 0 && c.recorded >= c.students
  return (
    <Link
      to={`/attendance/class/${c.id}`}
      className="flex flex-col justify-between gap-6 rounded-xl border border-rule bg-surface p-5 text-ink no-underline hover:border-muted"
    >
      <div>
        <h2 className="text-2xl font-bold">{c.name}</h2>
        <p className="tnum text-muted">
          {c.students} student{c.students === 1 ? '' : 's'}
          {c.classTeacher && ` · ${c.classTeacher}`}
        </p>
      </div>
      {done ? (
        <p className="tnum flex items-center gap-2 font-semibold text-ok">
          <CheckCircle2 size={18} aria-hidden="true" />
          Marked: {c.present} of {c.students} present
        </p>
      ) : c.recorded > 0 ? (
        <p className="tnum font-bold text-alert">
          Only {c.recorded} of {c.students} marked
        </p>
      ) : (
        <p className="font-bold text-alert">{date ? 'Not marked yet' : 'Not marked'}</p>
      )}
    </Link>
  )
}

export default function Attendance() {
  const { reload } = useAuth()
  const [state, setState] = useState({ data: null, error: null })

  useEffect(() => {
    let current = true
    api('/attendance/overview/')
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

  return (
    <div>
      <h1 className="text-4xl font-bold">Attendance</h1>
      {data && (
        <p className="mt-2 text-muted">
          {longDate(data.date)}. {data.term.name}, {data.session}.
        </p>
      )}
      <AttendanceTabs />

      {error && (
        <p role="alert" className="mt-6 max-w-xl rounded-lg border border-alert p-3 text-alert">
          {error}
        </p>
      )}
      {!data && !error && <p className="mt-6 text-muted" role="status">Loading classes</p>}

      {data && !data.isSchoolDay && (
        <p role="status" className="mt-6 max-w-xl rounded-lg border border-rule bg-surface p-4">
          <span className="font-bold">No register today.</span> {data.reason} You can still open a class to fix an earlier day.
        </p>
      )}

      {data && data.classes.length === 0 && (
        <div className="mt-6 max-w-xl rounded-xl border border-rule bg-surface p-6">
          <p className="text-lg font-semibold">You are not the class teacher of any class yet.</p>
          <p className="mt-1 text-muted">Ask the administrator to assign you a class in Staff, and it will appear here.</p>
        </div>
      )}

      {data && data.classes.length > 0 && (
        <>
          <p className="mt-6 text-muted">
            {data.isSchoolDay
              ? `Choose a class to take today's register. ${data.classes.filter((c) => c.students > 0 && c.recorded >= c.students).length} of ${data.classes.length} marked so far.`
              : 'Choose a class.'}
          </p>
          <ul className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {data.classes.map((c) => (
              <li key={c.id} className="contents">
                <ClassCard c={c} date={data.isSchoolDay} />
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
