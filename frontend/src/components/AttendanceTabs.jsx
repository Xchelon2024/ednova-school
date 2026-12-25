import { NavLink } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import { ADMINS } from '../auth/roles'

const link = ({ isActive }) =>
  `rounded-lg px-4 py-2 font-bold no-underline ${isActive ? 'bg-board text-chalk' : 'border border-rule bg-surface text-ink hover:border-muted'}`

export default function AttendanceTabs() {
  const { can } = useAuth()
  const admin = can(ADMINS)
  return (
    <nav aria-label="Attendance" className="mt-6 flex gap-2">
      <NavLink to={admin ? '/attendance' : '/my-classes'} end className={link}>
        {admin ? 'Take the register' : 'My class'}
      </NavLink>
      <NavLink to="/attendance/history" className={link}>
        History
      </NavLink>
    </nav>
  )
}
