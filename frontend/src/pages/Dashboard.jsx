import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Check, ChevronRight } from 'lucide-react'
import Button from '../components/Button'
import StudentDashboard from './StudentDashboard'
import { useAuth } from '../auth/AuthContext'
import { api } from '../lib/api'
import { ADMINS, ATTENDANCE_ROLES, LEADERS, MONEY, TEACHING } from '../auth/roles'
import { Card, StatTile } from '../components/Card'
import { BarList, LineChart, Ring } from '../components/charts'
import {
  announcements,
  attendanceTarget,
  attendanceWeek,
  averageScores,
  events,
  fees,
  messages,
  passMark,
  payments,
  register,
  resultsProgress,
  sparks,
  staff,
} from '../data/sample'

const moneyCompact = new Intl.NumberFormat('en-NG', {
  style: 'currency',
  currency: 'NGN',
  notation: 'compact',
  maximumFractionDigits: 1,
})
const moneyFull = new Intl.NumberFormat('en-NG', {
  style: 'currency',
  currency: 'NGN',
  maximumFractionDigits: 0,
})

function greeting(now) {
  const h = now.getHours()
  if (h < 12) return 'Good morning'
  if (h < 17) return 'Good afternoon'
  return 'Good evening'
}

function daysAway(n) {
  if (n === 1) return 'Tomorrow'
  return `In ${n} days`
}

function sampleAttendance() {
  return {
    live: false,
    isSchoolDay: true,
    reason: '',
    register: register.map((r) => ({ ...r, id: null, recorded: r.marked ? r.total : 0 })),
    week: attendanceWeek,
  }
}

function liveAttendance(data) {
  return {
    live: true,
    isSchoolDay: data.isSchoolDay,
    reason: data.reason,
    register: data.classes.map((c) => ({
      cls: c.name,
      id: c.id,
      present: c.present,
      total: c.students,
      recorded: c.recorded,
      marked: c.students > 0 && c.recorded >= c.students,
    })),
    week: data.week.map((w) => ({ label: w.label, value: w.value })),
  }
}

function figures(att, activeFees, activeResults) {
  const rows = att.register
  const marked = rows.filter((r) => r.marked)
  const enrolled = rows.reduce((s, r) => s + r.total, 0)
  const startedRows = rows.filter((r) => r.recorded > 0)
  const presentNow = startedRows.reduce((s, r) => s + (r.present ?? 0), 0)
  const presentOf = startedRows.reduce((s, r) => s + r.recorded, 0)
  const byLevel = {}
  for (const r of rows) {
    const level = (r.cls.match(/^(JSS|SS) ?\d/) ?? [r.cls])[0]
    byLevel[level] = (byLevel[level] ?? 0) + r.total
  }
  const levels = Object.entries(byLevel).map(([label, value]) => ({ label, value }))
  const last2 = att.week.slice(-2)
  const progressList = activeResults.length ? activeResults : resultsProgress
  const resultsAvg = Math.round(
    progressList.reduce((s, r) => s + r.value, 0) / Math.max(1, progressList.length),
  )
  const lowest = [...progressList].sort((a, b) => a.value - b.value)[0] ?? {
    label: 'Results',
    value: 0,
  }
  const expected = Number(activeFees?.expected ?? fees.expected) || 0
  const collected = Number(activeFees?.collected ?? fees.collected) || 0
  const feesPct = expected > 0 ? Math.round((collected / expected) * 100) : 0
  const outstanding = Math.max(0, expected - collected)

  return {
    ...att,
    marked,
    enrolled,
    presentNow,
    presentOf,
    presentPct: presentOf ? Math.round((presentNow / presentOf) * 100) : null,
    pointsVsYesterday: last2.length === 2 ? last2[1].value - last2[0].value : null,
    levels,
    levelMax: Math.max(10, Math.ceil(Math.max(0, ...levels.map((l) => l.value)) / 10) * 10),
    resultsAvg,
    lowest,
    feesPct,
    outstanding,
  }
}

function Register({ f }) {
  const rows = f.register
  return (
    <section
      aria-labelledby="register-title"
      className="notebook col-span-2 flex flex-col md:col-span-6 xl:col-span-5 xl:row-span-2"
    >
      <div className="flex items-baseline justify-between gap-3 py-5 pr-5 pl-12 sm:pl-[4.25rem]">
        <div>
          <h2 id="register-title" className="text-lg font-semibold">
            Today's register
          </h2>
          <p className="text-muted">
            {f.isSchoolDay ? `${f.marked.length} of ${rows.length} classes marked` : 'No school today'}
          </p>
        </div>
      </div>
      {!f.isSchoolDay ? (
        <p className="border-t border-rule py-4 pr-5 pl-12 text-muted sm:pl-[4.25rem]">{f.reason}</p>
      ) : rows.length === 0 ? (
        <p className="border-t border-rule py-4 pr-5 pl-12 text-muted sm:pl-[4.25rem]">
          You are not the class teacher of any class yet.
        </p>
      ) : (
        <ul>
          {rows.map((r) => (
            <li
              key={r.cls}
              className="flex min-h-12 items-center gap-3 border-t border-rule pr-4 pl-12 sm:pr-5 sm:pl-[4.25rem]"
            >
              <span className="w-16 shrink-0 font-bold">{r.cls}</span>
              {r.marked ? (
                <span className="tnum text-muted">
                  {r.present} of {r.total} present
                </span>
              ) : r.recorded > 0 ? (
                <span className="tnum whitespace-nowrap font-bold text-alert">
                  {r.recorded} of {r.total} marked
                </span>
              ) : (
                <span className="whitespace-nowrap font-bold text-alert">Not marked</span>
              )}
              <span className="ml-auto">
                {r.marked ? (
                  <Check size={18} className="text-ok" aria-label="Marked" />
                ) : r.id ? (
                  <Link
                    to={`/attendance/class/${r.id}`}
                    className="whitespace-nowrap font-bold text-blue underline underline-offset-2"
                  >
                    Take register
                  </Link>
                ) : (
                  <a
                    href="/attendance/"
                    className="whitespace-nowrap font-bold text-blue underline underline-offset-2"
                  >
                    Take register
                  </a>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
      {f.isSchoolDay && f.presentOf > 0 && (
        <p className="tnum mt-auto border-t border-rule py-4 pr-5 pl-12 text-muted sm:pl-[4.25rem]">
          <span className="font-bold text-ink">
            {f.presentNow} of {f.presentOf}
          </span>{' '}
          students present or late in the {f.marked.length} classes marked so far.
        </p>
      )}
    </section>
  )
}

function Rows({ children }) {
  return <ul className="divide-y divide-rule border-y border-rule">{children}</ul>
}

function tileSpan(n) {
  if (n >= 4) return 'md:col-span-3 xl:col-span-3'
  if (n === 3) return 'md:col-span-2 xl:col-span-4'
  if (n === 2) return 'md:col-span-3 xl:col-span-6'
  return 'md:col-span-6 xl:col-span-12'
}

export default function Dashboard() {
  const { user } = useAuth()
  return user.role === 'STUDENT' ? <StudentDashboard /> : <SchoolDashboard />
}

function SchoolDashboard() {
  const { can, reload } = useAuth()
  const wantsAttendance = can(ATTENDANCE_ROLES)
  const [att, setAtt] = useState({
    status: wantsAttendance ? 'loading' : 'sample',
    data: null,
    message: '',
  })
  const [overview, setOverview] = useState({ status: 'loading', data: null })

  useEffect(() => {
    let current = true
    api('/dashboard/overview/')
      .then((data) => current && setOverview({ status: 'live', data }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setOverview({ status: 'fallback', data: null })
      })
    return () => {
      current = false
    }
  }, [reload])

  useEffect(() => {
    if (!wantsAttendance) return
    let current = true
    api('/attendance/overview/')
      .then((data) => current && setAtt({ status: 'live', data, message: '' }))
      .catch((ex) => {
        if (!current) return
        if (ex.status === 401) reload()
        else setAtt({ status: 'unavailable', data: null, message: ex.message })
      })
    return () => {
      current = false
    }
  }, [wantsAttendance, reload])

  if (att.status === 'loading' && overview.status === 'loading') {
    return (
      <p className="text-muted" role="status">
        Loading your dashboard
      </p>
    )
  }
  return <DashboardView att={att} overview={overview} />
}

function DashboardView({ att, overview }) {
  const { user, can } = useAuth()
  const [now] = useState(() => new Date())
  const canAtt = can(ATTENDANCE_ROLES)
  const liveAtt = att.status !== 'sample'
  const unavailableAtt = att.status === 'unavailable'
  const ov = overview.data

  const activeFees = ov?.fees ?? fees
  const activePayments = ov?.payments?.length ? ov.payments : payments
  const activeStaff = ov?.staff ?? staff
  const activeResults = ov?.resultsProgress?.length ? ov.resultsProgress : resultsProgress

  const f = figures(
    unavailableAtt
      ? { live: true, isSchoolDay: false, reason: att.message, register: [], week: [] }
      : liveAtt
        ? liveAttendance(att.data)
        : sampleAttendance(),
    activeFees,
    activeResults,
  )

  const activeClassBars = ov?.studentsByClass?.length ? ov.studentsByClass : f.levels
  const classBarMax = Math.max(
    10,
    Math.ceil(Math.max(0, ...activeClassBars.map((l) => l.value)) / 10) * 10,
  )

  const leader = can(LEADERS)
  const teaching = can(TEACHING)
  const money = can(MONEY)
  const studentOnly = !teaching && !money
  const firstName = user.fullName.split(' ')[0]
  const today = now.toLocaleDateString('en-NG', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
  const pending = f.register.length - f.marked.length
  // Admins get the school-wide attendance page. A teacher goes straight to their own register.
  const ownArm = f.register[0]?.id
  const attendanceTo = can(ADMINS) ? '/attendance' : ownArm ? `/attendance/class/${ownArm}` : '/my-classes'

  const totalStudentsCount = ov?.counts?.total_students ?? f.enrolled
  const studentsNote = ov?.counts
    ? `${ov.counts.session_students} in active session`
    : liveAtt
      ? `in ${f.register.length} class${f.register.length === 1 ? '' : 'es'}`
      : `${sparks.students.at(-1) - sparks.students[0]} more since term began`

  const attention = [
    canAtt &&
      liveAtt &&
      f.isSchoolDay &&
      pending > 0 && {
        text: `${pending} class${pending === 1 ? ' has' : 'es have'} not taken attendance today`,
        to: attendanceTo,
      },
    canAtt &&
      !liveAtt && {
        text: `${pending} classes have not taken attendance today`,
        to: '/attendance/',
      },
    teaching && {
      text: `${f.lowest.label} results are only ${f.lowest.value}% entered`,
      to: '/reports',
    },
    money && {
      text: `${moneyCompact.format(f.outstanding)} in fees is still outstanding`,
      to: '/finance/',
    },
        {
      text: `${messages.unread} unread messages, ${messages.needReply} need a reply`,
      to: '/messages',
    },

  ].filter(Boolean)

  const tileCount = [teaching, canAtt, leader, money].filter(Boolean).length
  const span = tileSpan(tileCount)
  const hasLiveOverview = overview.status === 'live' && Boolean(ov)

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-bold sm:text-5xl">
            {greeting(now)}, {firstName}
          </h1>
          <p className="mt-2 text-muted">
            {today}
            {ov?.session && ov?.term ? ` · ${ov.term}, ${ov.session}` : ''}
            <span className="ml-3 rounded border border-rule px-2 py-0.5 text-sm">
              {hasLiveOverview ? 'Live data' : canAtt ? 'Attendance is live' : 'Sample data'}
            </span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canAtt && (
            <Button as={Link} to={attendanceTo} variant="primary">
              Take attendance
            </Button>
          )}
          {teaching && (
            <Button as={Link} to="/reports">
              Term &amp; annual reports
            </Button>
          )}
          {money && (
            <Button variant={canAtt || teaching ? 'secondary' : 'primary'} href="/finance/">
              Record payment
            </Button>
          )}
          {studentOnly && (
            <Button variant="primary" as={Link} to="/reports">
              See my results
            </Button>
          )}
        </div>
      </header>

      <div className="mt-8 grid grid-flow-dense grid-cols-2 gap-4 md:grid-cols-6 xl:grid-cols-12">
        {teaching && (
          <StatTile
            span={span}
            tone="board"
            label="Students"
            value={totalStudentsCount}
            note={studentsNote}
            spark={hasLiveOverview || liveAtt ? undefined : sparks.students}
          />
        )}
        {canAtt && (
          <StatTile
            span={span}
            label="Present today"
            value={f.presentPct == null ? '—' : `${f.presentPct}%`}
            trend={
              f.presentPct == null
                ? undefined
                : f.pointsVsYesterday == null
                  ? 'flat'
                  : f.pointsVsYesterday >= 0
                    ? 'good'
                    : 'bad'
            }
            note={
              f.presentPct == null
                ? f.isSchoolDay
                  ? 'No register taken yet'
                  : 'No school today'
                : f.pointsVsYesterday == null
                  ? `${f.presentNow} of ${f.presentOf} students`
                  : `${Math.abs(f.pointsVsYesterday)} point${Math.abs(f.pointsVsYesterday) === 1 ? '' : 's'} ${f.pointsVsYesterday >= 0 ? 'up' : 'down'} on the day before`
            }
            spark={
              liveAtt
                ? f.week.length > 1
                  ? f.week.map((w) => w.value)
                  : undefined
                : sparks.attendance
            }
          />
        )}
        {leader && (
          <StatTile
            span={span}
            label="Teachers in school"
            value={activeStaff.present}
            unit={`of ${activeStaff.total}`}
            trend="flat"
            note={`${Math.max(0, activeStaff.total - activeStaff.present)} absent or on leave`}
          />
        )}
        {money && (
          <StatTile
            span={span}
            tone="mark"
            label="Fees collected"
            value={moneyCompact.format(activeFees.collected)}
            note={`${f.feesPct}% of ${moneyCompact.format(activeFees.expected)}`}
            spark={hasLiveOverview ? undefined : sparks.fees}
          />
        )}
        {money && (
          <StatTile
            span={span}
            label="Still to collect"
            value={moneyCompact.format(f.outstanding)}
            trend="bad"
            note={`${Math.max(0, 100 - f.feesPct)}% of fees unpaid`}
          />
        )}

        {canAtt && (
          <Card
            title="Attendance"
            link={
              liveAtt
                ? { label: can(ADMINS) ? 'Open attendance' : 'Open register', to: attendanceTo }
                : { label: 'Open attendance', href: '/attendance/' }
            }
            span="col-span-2 md:col-span-6 xl:col-span-4"
          >
            {f.week.length < 2 ? (
              <p className="text-muted">
                There aren't enough days of attendance yet to show a trend. Take the register each
                school day and it will appear here.
              </p>
            ) : (
              (() => {
                const values = f.week.map((w) => w.value)
                const min = Math.max(
                  0,
                  Math.floor((Math.min(...values, attendanceTarget) - 5) / 5) * 5,
                )
                const step = 100 - min > 30 ? 10 : 5
                const ticks = []
                for (let t = min; t <= 100; t += step) ticks.push(t)
                return (
                  <>
                    <p className="mb-3 text-muted">
                      Share of students present or late on each of the last {f.week.length} school
                      days with a register, against a {attendanceTarget}% target.
                    </p>
                    <LineChart
                      data={f.week}
                      min={min}
                      max={100}
                      ticks={ticks}
                      target={attendanceTarget}
                      targetLabel={`Target ${attendanceTarget}%`}
                      description={`Attendance: ${f.week.map((w) => `${w.label} ${w.value}%`).join(', ')}.`}
                    />
                  </>
                )
              })()
            )}
          </Card>
        )}

        {canAtt && <Register f={f} />}

        {money && (
          <Card tone="board" title="Fees this term" span="col-span-2 md:col-span-3 xl:col-span-3">
            <div className="flex flex-1 flex-col items-center justify-center gap-4 py-2">
              <Ring pct={f.feesPct} label={`${f.feesPct}% of fees collected`} />
              <div className="text-center">
                <p className="tnum text-xl font-bold">
                  {moneyCompact.format(activeFees.collected)} collected
                </p>
                <p className="tnum text-chalk-muted">
                  {moneyCompact.format(f.outstanding)} still to collect
                </p>
              </div>
            </div>
          </Card>
        )}

        {teaching && (
          <Card
            title="Average score by class"
            link={{ label: 'Open reports', to: '/reports' }}
            span="col-span-2 md:col-span-6 xl:col-span-4"
          >
            <BarList
              items={averageScores}
              max={80}
              reference={{ value: passMark, label: `Pass mark ${passMark}` }}
              format={(v) => `${v}`}
            />
          </Card>
        )}

        <Card title="Needs attention" span="col-span-2 md:col-span-3 xl:col-span-3">
          <Rows>
            {attention.map((i) => (
              <li key={i.text}>
                {i.to ? (
                  <Link
                    to={i.to}
                    className="flex items-center justify-between gap-3 py-3 text-ink no-underline hover:text-blue"
                  >
                    <span>{i.text}</span>
                    <ChevronRight size={18} className="shrink-0 text-blue" aria-hidden="true" />
                  </Link>
                ) : (
                  <a
                    href={i.href}
                    className="flex items-center justify-between gap-3 py-3 text-ink no-underline hover:text-blue"
                  >
                    <span>{i.text}</span>
                    <ChevronRight size={18} className="shrink-0 text-blue" aria-hidden="true" />
                  </a>
                )}
              </li>
            ))}
          </Rows>
        </Card>

        {leader && (
          <Card title="Students by class" span="col-span-2 md:col-span-3 xl:col-span-4">
            <BarList items={activeClassBars} max={classBarMax} format={(v) => `${v}`} />
          </Card>
        )}

        {money && (
          <Card
            title="Latest payments"
            link={{ label: 'Open finance', to: '/finance/' }}
            span="col-span-2 md:col-span-3 xl:col-span-4"
          >
            <Rows>
              {activePayments.map((p) => (
                <li key={`${p.receipt}-${p.when}`} className="flex items-center gap-3 py-2.5">
                  <span className="font-bold">Receipt {p.receipt}</span>
                  <span className="text-muted">
                    {p.cls}, {p.when}
                  </span>
                  <span className="tnum ml-auto font-bold">{moneyFull.format(p.amount)}</span>
                </li>
              ))}
            </Rows>
          </Card>
        )}

        <Card title="Coming up" span="col-span-2 md:col-span-6 xl:col-span-4">
          <Rows>
            {events.map((e) => {
              const d = new Date(now)
              d.setDate(d.getDate() + e.inDays)
              return (
                <li key={e.title} className="flex items-center gap-3 py-2.5">
                  <div className="flex size-12 shrink-0 flex-col items-center justify-center rounded-lg bg-paper leading-none">
                    <span className="font-display text-xl font-bold">{d.getDate()}</span>
                    <span className="text-xs text-muted">
                      {d.toLocaleDateString('en-NG', { month: 'short' })}
                    </span>
                  </div>
                  <div>
                    <p className="font-bold">{e.title}</p>
                    <p className="text-muted">{daysAway(e.inDays)}</p>
                  </div>
                </li>
              )
            })}
          </Rows>
        </Card>

        {teaching && (
          <Card
            title="Results entered this term"
            link={{ label: 'Open reports', to: '/reports' }}
            span="col-span-2 md:col-span-3 xl:col-span-7"
          >
            <BarList items={activeResults} />
          </Card>
        )}

        <Card
          title="Announcements"
          link={{ label: 'Open messages', to: '/messages/' }}
          span={`col-span-2 md:col-span-3 ${teaching ? 'xl:col-span-5' : 'xl:col-span-8'}`}
        >
          <Rows>
            {announcements.map((a) => (
              <li key={a.title} className="py-3">
                <p className="font-bold">{a.title}</p>
                <p className="text-muted">{a.meta}</p>
              </li>
            ))}
          </Rows>
        </Card>
      </div>
    </>
  )
}
