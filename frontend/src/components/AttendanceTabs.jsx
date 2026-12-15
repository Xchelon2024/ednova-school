import { NavLink } from 'react-router'

const link = ({ isActive }) =>
  `rounded-lg px-4 py-2 font-bold no-underline ${isActive ? 'bg-board text-chalk' : 'border border-rule bg-surface text-ink hover:border-muted'}`

export default function AttendanceTabs() {
  return (
    <nav aria-label="Attendance" className="mt-6 flex gap-2">
      <NavLink to="/attendance" end className={link}>
        Take the register
      </NavLink>
      <NavLink to="/attendance/history" className={link}>
        History
      </NavLink>
    </nav>
  )
}
