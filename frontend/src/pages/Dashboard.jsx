import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Check, ChevronRight } from 'lucide-react'
import Button from '../components/Button'
import { useAuth } from '../auth/AuthContext'
import { api } from '../lib/api'
import { ATTENDANCE_ROLES, LEADERS, MONEY, TEACHING } from '../auth/roles'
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
const moneyFull = new Intl.NumberFormat('en-NG', { style: 'currency', currency: 'NGN', maximumFractionDigits: 0 })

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

// Today's register and the week's trend. For people who can use attendance these come from the
// server; everyone else still sees the sample data. Everything is worked out from one list so
// the cards agree with each other.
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

function figures(att) {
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
  const resultsAvg = Math.round(resultsProgress.reduce((s, r) => s + r.value, 0) / resultsProgress.length)
  const lowest = [...resultsProgress].sort((a, b) => a.value - b.value)[0]
  const feesPct = Math.round((fees.collected / fees.expected) * 100)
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
    outstanding: fees.expected - fees.collected,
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
        <p className="border-t border-rule py-4 pr-5 pl-12 text-muted sm:pl-[4.25rem]">You are not the class teacher of any class yet.</p>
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
                  <Link to={`/attendance/class/${r.id}`} className="whitespace-nowrap font-bold text-blue underline underline-offset-2">
                    Take register
                  </Link>
                ) : (
                  <a href="/attendance/" className="whitespace-nowrap font-bold text-blue underline underline-offset-2">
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
          <span className="font-bold text-ink">{f.presentNow} of {f.presentOf}</span> students present or late in the {f.marked.length} classes marked so far.
        </p>
      )}
    </section>
  )
}

function Rows({ children }) {
  return <ul className="divide-y divide-rule border-y border-rule">{children}</ul>
}

// Wider tiles when fewer are shown, so the row always fills.
function tileSpan(n) {
  if (n >= 4) return 'md:col-span-3 xl:col-span-3'
  if (n === 3) return 'md:col-span-2 xl:col-span-4'
  if (n === 2) return 'md:col-span-3 xl:col-span-6'
  return 'md:col-span-6 xl:col-span-12'
}

export default function Dashboard() {
  const { can, reload } = useAuth()
  const wantsAttendance = can(ATTENDANCE_ROLES)
  const [att, setAtt] = useState({ status: wantsAttendance ? 'loading' : 'sample', data: null, message: '' })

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

  if (att.status === 'loading') {
    return (
      <p className="text-muted" role="status">
        Loading your dashboard
      </p>
    )
  }
  return <DashboardView att={att} />
}

function DashboardView({ att }) {
  const { user, can } = useAuth()
  const [now] = useState(() => new Date())
  const canAtt = can(ATTENDANCE_ROLES)
  const live = att.status !== 'sample' // real attendance figures, or a message explaining why there are none
  const unavailable = att.status === 'unavailable'
  const f = figures(
    unavailable
      ? { live: true, isSchoolDay: false, reason: att.message, register: [], week: [] }
      : live
        ? liveAttendance(att.data)
        : sampleAttendance(),
  )
  const leader = can(LEADERS)
  const teaching = can(TEACHING)
  const money = can(MONEY)
  const studentOnly = !teaching && !money
  const firstName = user.fullName.split(' ')[0]
  const today = now.toLocaleDateString('en-NG', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
  const pending = f.register.length - f.marked.length

  const attention = [
    canAtt && live && f.isSchoolDay && pending > 0 && { text: `${pending} class${pending === 1 ? ' has' : 'es have'} not taken attendance today`, to: '/attendance' },
    canAtt && !live && { text: `${pending} classes have not taken attendance today`, href: '/attendance/' },
    teaching && { text: `${f.lowest.label} results are only ${f.lowest.value}% entered`, href: '/results/' },
    money && { text: `${moneyCompact.format(f.outstanding)} in fees is still outstanding`, href: '/finance/' },
    { text: `${messages.unread} unread messages, ${messages.needReply} need a reply`, href: '/messages/' },
  ].filter(Boolean)

  const tileCount = [teaching, canAtt, leader, money, money].filter(Boolean).length
  const span = tileSpan(tileCount)

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-bold sm:text-5xl">
            {greeting(now)}, {firstName}
          </h1>
          <p className="mt-2 text-muted">
            {today}
            <span
              className="ml-3 rounded border border-rule px-2 py-0.5 text-sm"
              title={
                canAtt
                  ? 'Attendance figures are real. The other cards show examples until those parts of the school are connected.'
                  : "These figures are examples until the dashboard is connected to your school's data."
              }
            >
              {canAtt ? 'Attendance is live' : 'Sample data'}
            </span>
          </p>
        </div>
        {/* These go to the current Django pages until the React versions exist. */}
        <div className="flex flex-wrap gap-2">
          {canAtt && (
            <Button as={Link} to="/attendance" variant="primary">
              Take attendance
            </Button>
          )}
          {teaching && <Button href="/results/">Enter results</Button>}
          {money && (
            <Button variant={canAtt || teaching ? 'secondary' : 'primary'} href="/finance/">
              Record payment
            </Button>
          )}
          {studentOnly && (
            <Button variant="primary" href="/results/">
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
            value={f.enrolled}
            note={live ? `in ${f.register.length} class${f.register.length === 1 ? '' : 'es'}` : `${sparks.students.at(-1) - sparks.students[0]} more since term began`}
            spark={live ? undefined : sparks.students}
          />
        )}
        {canAtt && (
          <StatTile
            span={span}
            label="Present today"
            value={f.presentPct == null ? '—' : `${f.presentPct}%`}
            trend={f.presentPct == null ? undefined : f.pointsVsYesterday == null ? 'flat' : f.pointsVsYesterday >= 0 ? 'good' : 'bad'}
            note={
              f.presentPct == null
                ? f.isSchoolDay
                  ? 'No register taken yet'
                  : 'No school today'
                : f.pointsVsYesterday == null
                  ? `${f.presentNow} of ${f.presentOf} students`
                  : `${Math.abs(f.pointsVsYesterday)} point${Math.abs(f.pointsVsYesterday) === 1 ? '' : 's'} ${f.pointsVsYesterday >= 0 ? 'up' : 'down'} on the day before`
            }
            spark={live ? (f.week.length > 1 ? f.week.map((w) => w.value) : undefined) : sparks.attendance}
          />
        )}
        {leader && (
          <StatTile
            span={span}
            label="Teachers in school"
            value={staff.present}
            unit={`of ${staff.total}`}
            trend="flat"
            note={`${staff.total - staff.present} absent or on leave`}
          />
        )}
        {money && (
          <StatTile
            span={span}
            tone="mark"
            label="Fees collected"
            value={moneyCompact.format(fees.collected)}
            note={`${f.feesPct}% of ${moneyCompact.format(fees.expected)}`}
            spark={sparks.fees}
          />
        )}
        {money && (
          <StatTile
            span={span}
            label="Still to collect"
            value={moneyCompact.format(f.outstanding)}
            trend="bad"
            note={`${100 - f.feesPct}% of fees unpaid`}
          />
        )}

        {canAtt && (
          <Card
            title="Attendance"
            link={live ? { label: 'Open attendance', to: '/attendance' } : { label: 'Open attendance', href: '/attendance/' }}
            span="col-span-2 md:col-span-6 xl:col-span-4"
          >
            {f.week.length < 2 ? (
              <p className="text-muted">There aren't enough days of attendance yet to show a trend. Take the register each school day and it will appear here.</p>
            ) : (
              (() => {
                const values = f.week.map((w) => w.value)
                const min = Math.max(0, Math.floor((Math.min(...values, attendanceTarget) - 5) / 5) * 5)
                const step = 100 - min > 30 ? 10 : 5
                const ticks = []
                for (let t = min; t <= 100; t += step) ticks.push(t)
                return (
                  <>
                    <p className="mb-3 text-muted">Share of students present or late on each of the last {f.week.length} school days with a register, against a {attendanceTarget}% target.</p>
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
                <p className="tnum text-xl font-bold">{moneyCompact.format(fees.collected)} collected</p>
                <p className="tnum text-chalk-muted">{moneyCompact.format(f.outstanding)} still to collect</p>
              </div>
            </div>
          </Card>
        )}

        {teaching && (
          <Card
            title="Average score by class"
            link={{ label: 'Open results', href: '/results/' }}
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
                  <Link to={i.to} className="flex items-center justify-between gap-3 py-3 text-ink no-underline hover:text-blue">
                    <span>{i.text}</span>
                    <ChevronRight size={18} className="shrink-0 text-blue" aria-hidden="true" />
                  </Link>
                ) : (
                  <a href={i.href} className="flex items-center justify-between gap-3 py-3 text-ink no-underline hover:text-blue">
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
            <BarList items={f.levels} max={f.levelMax} format={(v) => `${v}`} />
          </Card>
        )}

        {money && (
          <Card
            title="Latest payments"
            link={{ label: 'Open finance', href: '/finance/' }}
            span="col-span-2 md:col-span-3 xl:col-span-4"
          >
            <Rows>
              {payments.map((p) => (
                <li key={p.receipt} className="flex items-center gap-3 py-2.5">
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
                    <span className="text-xs text-muted">{d.toLocaleDateString('en-NG', { month: 'short' })}</span>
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
            link={{ label: 'Open results', href: '/results/' }}
            span="col-span-2 md:col-span-3 xl:col-span-7"
          >
            <BarList items={resultsProgress} />
          </Card>
        )}

        <Card
          title="Announcements"
          link={{ label: 'Open messages', href: '/messages/' }}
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
