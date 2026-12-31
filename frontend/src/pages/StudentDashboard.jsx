import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Award, ChevronRight, FileSpreadsheet, MessageSquare, Wallet } from 'lucide-react'
import Button from '../components/Button'
import SchemeModal from '../components/SchemeModal'
import FeesModal from '../components/FeesModal'
import { useAuth } from '../auth/AuthContext'
import { api } from '../lib/api'
import { naira } from '../lib/money'

function greeting(now) {
  const h = now.getHours()
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
}

const shortDate = (v) => new Date(v).toLocaleDateString('en-NG', { day: 'numeric', month: 'short' })

export default function StudentDashboard() {
  const { user, reload } = useAuth()
  const [state, setState] = useState({ data: null, error: '' })
  const [attempt, setAttempt] = useState(0)
  const [now] = useState(() => new Date())
  const [subject, setSubject] = useState(null) // whose scheme of work is open
  const [showFees, setShowFees] = useState(false)

  useEffect(() => {
    let current = true
    api('/dashboard/student/')
      .then((data) => current && setState({ data, error: '' }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setState({ data: null, error: ex.message })
      })
    return () => {
      current = false
    }
  }, [attempt, reload])

  const { data, error } = state

  if (error) {
    return (
      <div className="max-w-xl">
        <p role="alert" className="font-bold text-alert">{error}</p>
        <Button as="button" type="button" className="mt-4" onClick={() => setAttempt((n) => n + 1)}>
          Try again
        </Button>
      </div>
    )
  }
  if (!data) {
    return (
      <p className="text-muted" role="status">
        Loading your dashboard
      </p>
    )
  }

  const owing = Number(data.fees.owing)
  const feeLabel = owing > 0 ? `${naira(owing)} owing` : data.fees.invoices.length ? 'fully paid' : 'no invoice yet'

  const today = now.toLocaleDateString('en-NG', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-bold sm:text-5xl">
            {greeting(now)}, {user.fullName.split(' ')[0]}
          </h1>
          <p className="mt-2 text-muted">
            {today}
            {data.classLabel && ` · ${data.classLabel}`}
            {data.term && ` · ${data.term}`}
            {data.session && `, ${data.session}`}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button
            as="button"
            type="button"
            onClick={() => setShowFees(true)}
            aria-haspopup="dialog"
            className={`px-5 py-3 text-lg ${owing > 0 ? '!border-mark !bg-mark !text-mark-ink' : ''}`}
          >
            <Wallet size={20} aria-hidden="true" />
            Fees: {feeLabel}
          </Button>
          <Button as={Link} to="/results" variant="primary" className="px-6 py-3 text-lg">
            <FileSpreadsheet size={20} aria-hidden="true" />
            My results
          </Button>
          {data.annualReport && (data.annualReport.url ? (
            <Button href={data.annualReport.url} className="px-6 py-3 text-lg">
              <Award size={20} aria-hidden="true" />
              Annual report
            </Button>
          ) : (
            <Button as="button" type="button" disabled className="px-6 py-3 text-lg opacity-50">
              <Award size={20} aria-hidden="true" />
              Annual report
            </Button>
          ))}
          {data.annualReport?.note && (
            <p className="w-full text-sm text-muted">{data.annualReport.note}</p>
          )}
        </div>
      </header>

      <div className="mt-8 grid gap-4 lg:grid-cols-12">
        <section
          aria-label="Term status"
          className="rounded-xl bg-board p-6 text-chalk lg:col-span-4"
        >
          <p className="text-4xl font-bold">{data.status.title}</p>
          <p className="mt-2 text-chalk-muted">{data.status.note}</p>
        </section>

        <section aria-labelledby="messages-title" className="rounded-xl border border-rule bg-surface p-5 lg:col-span-8">
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="messages-title" className="text-lg font-semibold">
              Recent messages
              {data.unread > 0 && (
                <span className="tnum ml-2 rounded-full bg-mark px-2.5 py-0.5 text-sm font-bold text-mark-ink">
                  {data.unread} new
                </span>
              )}
            </h2>
            <Link to="/messages" className="font-bold text-blue underline underline-offset-2">
              All messages
            </Link>
          </div>

          {data.messages.length === 0 ? (
            <p className="mt-4 flex items-center gap-2 text-muted">
              <MessageSquare size={18} aria-hidden="true" />
              You have no messages yet.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-rule">
              {data.messages.map((m) => (
                <li key={m.id}>
                  <Link to="/messages" className="flex items-center gap-3 py-3 text-ink no-underline">
                    <span className="min-w-0 flex-1">
                      <span className={`block truncate ${m.unread ? 'font-bold' : 'font-semibold'}`}>
                        {m.unread && <span className="sr-only">Unread: </span>}
                        {m.subject}
                      </span>
                      <span className="block truncate text-sm text-muted">{m.preview}</span>
                    </span>
                    <span className="tnum shrink-0 text-sm text-muted">{shortDate(m.date)}</span>
                    <ChevronRight size={16} className="shrink-0 text-muted" aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section aria-labelledby="subjects-title" className="mt-8">
        <h2 id="subjects-title" className="text-lg font-semibold">
          Subjects this term <span className="tnum text-muted">({data.subjects.length})</span>
        </h2>
        {data.subjects.length > 0 && <p className="text-sm text-muted">Tap a subject to see its scheme of work.</p>}
        {data.subjects.length === 0 ? (
          <p className="mt-3 text-muted">No subjects have been added for your class yet.</p>
        ) : (
          <ul className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
            {data.subjects.map((s) => (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => setSubject(s)}
                  aria-haspopup="dialog"
                  className="flex h-full w-full items-center gap-2 rounded-xl border border-rule bg-surface p-3 text-left hover:border-board"
                >
                  <span className="min-w-0 flex-1">
                    <span className="block font-bold">{s.name}</span>
                    {s.teacher && <span className="mt-0.5 block text-sm text-muted">{s.teacher}</span>}
                  </span>
                  <ChevronRight size={16} className="shrink-0 text-muted" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {showFees && <FeesModal fees={data.fees} onClose={() => setShowFees(false)} />}
      {subject && <SchemeModal subject={subject} onClose={() => setSubject(null)} />}
    </>
  )
}
