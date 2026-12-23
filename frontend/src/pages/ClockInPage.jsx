import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, ChevronDown, ChevronUp, Clock, LogIn, LogOut, Pencil, TriangleAlert } from 'lucide-react'
import Button from '../components/Button'
import { TextField } from '../components/Field'
import { api } from '../lib/api'
import { shortDate, toIso } from '../lib/dates'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'

const tabClass = (on) =>
  `rounded-lg px-4 py-2 font-bold ${on ? 'bg-board text-chalk' : 'border border-rule bg-surface text-ink hover:border-muted'}`

function Pill({ row }) {
  if (row.status === 'not_in')
    return (
      <span className="inline-flex items-center gap-1 font-semibold text-muted">
        <Clock size={14} aria-hidden="true" /> Not yet in
      </span>
    )
  return (
    <span className="inline-flex flex-wrap items-center gap-x-3 font-semibold">
      <span className="inline-flex items-center gap-1 text-ok">
        <CheckCircle2 size={14} aria-hidden="true" /> {row.status === 'out' ? 'Left' : 'Here'}
      </span>
      {row.late && (
        <span className="inline-flex items-center gap-1 text-alert">
          <TriangleAlert size={14} aria-hidden="true" /> Late {row.minutesLate} min
        </span>
      )}
    </span>
  )
}

function Tile({ label, value }) {
  return (
    <div className="rounded-xl border border-rule bg-surface p-4">
      <p className="text-muted">{label}</p>
      <p className="tnum mt-1 font-display text-4xl font-bold">{value}</p>
    </div>
  )
}

// The big buttons a staff member uses every day.
function MyDay({ data, onChanged }) {
  const toast = useToast()
  const { reload } = useAuth()
  const [busy, setBusy] = useState(false)
  const [confirmOut, setConfirmOut] = useState(false)
  const mine = data.mine

  async function act(path, okTitle, failTitle) {
    setBusy(true)
    try {
      const d = await api(`/staff-attendance/${path}/`, { method: 'POST' })
      toast.success(okTitle, d.message)
      setConfirmOut(false)
      onChanged()
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error(failTitle, ex.message)
      onChanged()
    } finally {
      setBusy(false)
    }
  }

  const big = 'h-16 w-full justify-center text-xl sm:w-72 disabled:opacity-60'
  return (
    <section aria-label="Your day" className="mt-6 rounded-xl border border-rule bg-surface p-6">
      <p className="text-muted">
        School starts at <b className="text-ink">{data.schoolStartLabel}</b>. Up to {data.graceMinutes} minutes after that still counts as on time.
      </p>

      {!mine && (
        <>
          <p className="mt-4 font-display text-2xl font-bold">You have not clocked in yet today.</p>
          <Button as="button" variant="primary" className={`mt-4 ${big}`} disabled={busy} onClick={() => act('clock-in', 'Clocked in', 'Not clocked in')}>
            <LogIn size={24} aria-hidden="true" />
            {busy ? 'Clocking in…' : 'Clock in'}
          </Button>
        </>
      )}

      {mine && !mine.clockOut && (
        <>
          <p className="mt-4 font-display text-2xl font-bold">
            You clocked in at {mine.clockIn}.{' '}
            {mine.late ? (
              <span className="text-alert">Late by {mine.minutesLate} minutes.</span>
            ) : (
              <span className="text-ok">On time.</span>
            )}
          </p>
          {!confirmOut ? (
            <Button as="button" variant="secondary" className={`mt-4 ${big}`} onClick={() => setConfirmOut(true)}>
              <LogOut size={24} aria-hidden="true" />
              Clock out
            </Button>
          ) : (
            <div role="alertdialog" aria-label="Confirm clock out" className="mt-4 rounded-lg border-2 border-alert p-4">
              <p className="text-lg font-bold">Clock out now? You cannot clock in again today.</p>
              <div className="mt-3 flex flex-wrap gap-3">
                <Button as="button" variant="primary" disabled={busy} onClick={() => act('clock-out', 'Clocked out', 'Not clocked out')}>
                  {busy ? 'Clocking out…' : 'Yes, clock out'}
                </Button>
                <Button as="button" variant="secondary" onClick={() => setConfirmOut(false)}>
                  No, stay clocked in
                </Button>
              </div>
            </div>
          )}
        </>
      )}

      {mine && mine.clockOut && (
        <p className="mt-4 font-display text-2xl font-bold">
          Done for today. In {mine.clockIn}, out {mine.clockOut}.
        </p>
      )}
      <p className="mt-4 text-sm text-muted">The time is taken from the school server, not from your phone.</p>
    </section>
  )
}

function FixDialog({ target, today, onClose, onSaved }) {
  const toast = useToast()
  const { reload } = useAuth()
  const [f, setF] = useState({
    date: target.date,
    clockIn: target.clockInTime || '',
    clockOut: target.clockOutTime || '',
    note: target.note || '',
  })
  const [busy, setBusy] = useState(false)
  const set = (name, value) => setF((x) => ({ ...x, [name]: value }))

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  async function send(remove) {
    setBusy(true)
    try {
      const d = await api('/staff-attendance/fix/', { method: 'POST', body: { staffPk: target.staffPk, remove, ...f } })
      toast.success(remove ? 'Record removed' : 'Record saved', d.message)
      onSaved()
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error(remove ? 'Record not removed' : 'Record not saved', ex.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-ink/50 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form
        role="dialog"
        aria-modal="true"
        aria-label="Correct clock-in"
        onSubmit={(e) => {
          e.preventDefault()
          send(false)
        }}
        className="w-full max-w-md rounded-xl border border-rule bg-surface p-6 shadow-2xl"
      >
        <h2 className="font-display text-2xl font-bold">Correct a clock-in</h2>
        <p className="mt-1 text-muted">{target.name}</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField name="date" label="Day" type="date" max={today} value={f.date} onChange={set} className="sm:col-span-2" required />
          <TextField name="clockIn" label="Clocked in" type="time" value={f.clockIn} onChange={set} required />
          <TextField name="clockOut" label="Clocked out" type="time" value={f.clockOut} onChange={set} optional />
          <TextField name="note" label="Reason" value={f.note} onChange={set} optional maxLength={200} placeholder="For example: phone was off" className="sm:col-span-2" />
        </div>
        <div className="mt-6 flex flex-wrap gap-3">
          <Button as="button" type="submit" variant="primary" disabled={busy}>
            {busy ? 'Saving…' : 'Save'}
          </Button>
          <Button as="button" type="button" onClick={onClose}>
            Cancel
          </Button>
          {target.hasRecord && (
            <Button as="button" type="button" className="ml-auto text-alert" disabled={busy} onClick={() => send(true)}>
              Remove this day
            </Button>
          )}
        </div>
      </form>
    </div>
  )
}

function DayTable({ days, onFix }) {
  if (!days.length) return <p className="py-3 text-muted">No clock-ins this month.</p>
  return (
    <table className="w-full text-left">
      <thead className="text-sm text-muted">
        <tr>
          <th className="py-2 pr-3 font-semibold">Day</th>
          <th className="py-2 pr-3 font-semibold">In</th>
          <th className="py-2 pr-3 font-semibold">Out</th>
          <th className="py-2 pr-3 font-semibold">Late</th>
          {onFix && <th className="py-2" />}
        </tr>
      </thead>
      <tbody>
        {days.map((d) => (
          <tr key={d.date} className="border-t border-rule">
            <td className="py-2 pr-3">{shortDate(d.date)}</td>
            <td className="tnum py-2 pr-3">{d.clockIn}</td>
            <td className="tnum py-2 pr-3">{d.clockOut || <span className="text-muted">Not clocked out</span>}</td>
            <td className="py-2 pr-3">{d.late ? <span className="font-semibold text-alert">{d.minutesLate} min late</span> : <span className="text-muted">On time</span>}</td>
            {onFix && (
              <td className="py-2 text-right">
                <button type="button" onClick={() => onFix(d)} className="inline-flex items-center gap-1 font-bold text-blue underline underline-offset-2">
                  <Pencil size={14} aria-hidden="true" /> Edit
                </button>
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function MonthView({ isLeader, startMonth, version, onFix }) {
  const { reload } = useAuth()
  const [month, setMonth] = useState(startMonth)
  const [state, setState] = useState({ data: null, error: null })
  const [open, setOpen] = useState(null)

  useEffect(() => {
    let cur = true
    api(`/staff-attendance/month/?month=${month}`)
      .then((data) => cur && setState({ data, error: null }))
      .catch((ex) => {
        if (!cur) return
        if (ex.status === 401) reload()
        else setState({ data: null, error: ex.message })
      })
    return () => {
      cur = false
    }
  }, [month, version, reload])

  const { data, error } = state
  return (
    <section aria-label="Month" className="mt-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <TextField name="month" label="Month" type="month" value={month} onChange={(_, v) => v && setMonth(v)} className="w-52" />
        {data && (
          <p className="text-muted">
            {data.schoolDays} school day{data.schoolDays === 1 ? '' : 's'} so far in {data.monthLabel}
          </p>
        )}
      </div>
      {error && (
        <p role="alert" className="mt-4 font-bold text-alert">
          {error}
        </p>
      )}
      {!data && !error && (
        <p className="mt-4 text-muted" role="status">
          Loading
        </p>
      )}

      {data && !isLeader && data.rows[0] && (
        <div className="mt-4 overflow-x-auto rounded-xl border border-rule bg-surface p-4">
          <p className="mb-2 font-semibold">
            {data.rows[0].present} day(s) present, {data.rows[0].late} late, {data.rows[0].absent} missed
          </p>
          <DayTable days={data.rows[0].days} />
        </div>
      )}

      {data && isLeader && (
        <div className="mt-4 overflow-x-auto rounded-xl border border-rule bg-surface">
          <table className="w-full min-w-[34rem] text-left">
            <thead className="text-sm text-muted">
              <tr>
                <th className="p-3 font-semibold">Staff</th>
                <th className="p-3 font-semibold">Present</th>
                <th className="p-3 font-semibold">Late</th>
                <th className="p-3 font-semibold">Minutes late</th>
                <th className="p-3 font-semibold">Missed days</th>
                <th className="p-3" />
              </tr>
            </thead>
            <tbody>
              {data.rows.map((r) => (
                <FragmentRow key={r.staffPk} r={r} open={open === r.staffPk} onToggle={() => setOpen(open === r.staffPk ? null : r.staffPk)} onFix={onFix} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function FragmentRow({ r, open, onToggle, onFix }) {
  const Chev = open ? ChevronUp : ChevronDown
  return (
    <>
      <tr className="border-t border-rule">
        <td className="p-3">
          <span className="font-semibold">{r.name}</span>
          <span className="block text-sm text-muted">{r.staffId}</span>
        </td>
        <td className="tnum p-3">{r.present}</td>
        <td className="tnum p-3">{r.late}</td>
        <td className="tnum p-3">{r.minutesLate}</td>
        <td className={`tnum p-3 ${r.absent ? 'font-bold text-alert' : ''}`}>{r.absent}</td>
        <td className="p-3 text-right">
          <button type="button" onClick={onToggle} aria-expanded={open} className="inline-flex items-center gap-1 font-bold text-blue underline underline-offset-2">
            Days <Chev size={14} aria-hidden="true" />
          </button>
        </td>
      </tr>
      {open && (
        <tr className="border-t border-rule bg-paper">
          <td colSpan={6} className="p-3">
            <DayTable days={r.days} onFix={(d) => onFix({ staffPk: r.staffPk, name: r.name, date: d.date, clockInTime: d.clockInTime, clockOutTime: d.clockOutTime, note: d.note, hasRecord: true })} />
            <button
              type="button"
              onClick={() => onFix({ staffPk: r.staffPk, name: r.name, date: toIso(new Date()), clockInTime: '', clockOutTime: '', note: '', hasRecord: false })}
              className="mt-2 font-bold text-blue underline underline-offset-2"
            >
              Add a missing day
            </button>
          </td>
        </tr>
      )}
    </>
  )
}

export default function ClockInPage() {
  const { reload } = useAuth()
  const [state, setState] = useState({ data: null, error: null })
  const [version, setVersion] = useState(0)
  const [tab, setTab] = useState('today')
  const [fix, setFix] = useState(null)
  const refresh = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    let cur = true
    api('/staff-attendance/today/')
      .then((data) => cur && setState({ data, error: null }))
      .catch((ex) => {
        if (!cur) return
        if (ex.status === 401) reload()
        else setState((s) => ({ ...s, error: ex.message }))
      })
    return () => {
      cur = false
    }
  }, [version, reload])

  // keep the board fresh while the page stays open
  useEffect(() => {
    const id = setInterval(refresh, 60000)
    return () => clearInterval(id)
  }, [refresh])

  const { data, error } = state
  const board = data?.board
  const closeFix = useCallback(() => setFix(null), [])

  return (
    <div>
      <h1 className="text-4xl font-bold">Clock in</h1>
      {data && <p className="mt-2 text-muted">{data.dateLabel}</p>}
      {error && (
        <p role="alert" className="mt-6 font-bold text-alert">
          {error}
        </p>
      )}
      {!data && !error && (
        <p className="mt-6 text-muted" role="status">
          Loading
        </p>
      )}

      {data && (
        <>
          {data.canClock ? (
            <MyDay data={data} onChanged={refresh} />
          ) : (
            <p role="status" className="mt-6 rounded-lg border border-rule bg-surface p-4 text-muted">
              {data.isLeader
                ? 'Your account has no staff profile, so you do not clock in yourself. You can see and correct everyone below.'
                : 'Your account has no active staff profile, so it cannot clock in. Ask the school office.'}
            </p>
          )}

          {data.isLeader ? (
            <>
              <nav aria-label="Clock-in views" className="mt-8 flex gap-2">
                <button type="button" onClick={() => setTab('today')} aria-pressed={tab === 'today'} className={tabClass(tab === 'today')}>
                  Today
                </button>
                <button type="button" onClick={() => setTab('month')} aria-pressed={tab === 'month'} className={tabClass(tab === 'month')}>
                  Month
                </button>
              </nav>

              {tab === 'today' && board && (
                <section aria-label="Today" className="mt-6">
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <Tile label="Staff" value={board.total} />
                    <Tile label="Here today" value={board.here} />
                    <Tile label="Late" value={board.late} />
                    <Tile label="Not yet in" value={board.notYet} />
                  </div>
                  <div className="mt-4 overflow-x-auto rounded-xl border border-rule bg-surface">
                    <table className="w-full min-w-[34rem] text-left">
                      <thead className="text-sm text-muted">
                        <tr>
                          <th className="p-3 font-semibold">Staff</th>
                          <th className="p-3 font-semibold">Status</th>
                          <th className="p-3 font-semibold">In</th>
                          <th className="p-3 font-semibold">Out</th>
                          <th className="p-3" />
                        </tr>
                      </thead>
                      <tbody>
                        {board.rows.map((r) => (
                          <tr key={r.staffPk} className="border-t border-rule">
                            <td className="p-3">
                              <span className="font-semibold">{r.name}</span>
                              <span className="block text-sm text-muted">{r.role}</span>
                            </td>
                            <td className="p-3">
                              <Pill row={r} />
                            </td>
                            <td className="tnum p-3">{r.clockIn || '—'}</td>
                            <td className="tnum p-3">{r.clockOut || '—'}</td>
                            <td className="p-3 text-right">
                              <button
                                type="button"
                                onClick={() => setFix({ staffPk: r.staffPk, name: r.name, date: data.date, clockInTime: r.clockInTime, clockOutTime: r.clockOutTime, note: r.note, hasRecord: r.status !== 'not_in' })}
                                className="inline-flex items-center gap-1 font-bold text-blue underline underline-offset-2"
                              >
                                <Pencil size={14} aria-hidden="true" /> {r.status === 'not_in' ? 'Add time' : 'Edit'}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
              {tab === 'month' && <MonthView isLeader startMonth={data.date.slice(0, 7)} version={version} onFix={setFix} />}
            </>
          ) : (
            data.canClock && <MonthView isLeader={false} startMonth={data.date.slice(0, 7)} version={version} />
          )}
        </>
      )}

      {fix && (
        <FixDialog
          key={`${fix.staffPk}-${fix.date}`}
          target={fix}
          today={data.date}
          onClose={closeFix}
          onSaved={() => {
            closeFix()
            refresh()
          }}
        />
      )}
    </div>
  )
}
