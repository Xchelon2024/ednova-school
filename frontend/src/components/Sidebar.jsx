import { NavLink } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import { navGroups, settingsItem } from '../nav'
import { TEACHING } from '../auth/roles'
import { useStaffUnread } from '../hooks/useStaffUnread'

function Logo() {
  return (
    <div className="flex items-center gap-3">
      <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
        <rect width="34" height="34" rx="8" fill="#e9f2ed" />
        <rect x="8" y="21" width="18" height="5" rx="1.5" fill="#ffe14d" />
        <path d="M9 9h16M9 15h16" stroke="#0f3b2e" strokeWidth="2.4" strokeLinecap="round" />
        <path d="M12 9v17" stroke="#e0484b" strokeWidth="1.6" />
      </svg>
      <div className="leading-tight">
        <div className="font-display text-xl font-bold text-chalk">EdNova</div>
        <div className="text-sm text-chalk-muted">School management</div>
      </div>
    </div>
  )
}

function Item({ item, onNavigate, badge = 0 }) {
  const Icon = item.icon
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        `flex items-center gap-3 rounded-md px-3 py-2 no-underline hover:text-chalk ${
          isActive ? 'text-chalk' : 'text-chalk-muted'
        }`
      }
    >
      {({ isActive }) => (
        <>
          <Icon size={18} aria-hidden="true" />
          <span className={isActive ? 'marker font-bold' : ''}>{item.label}</span>
          {badge > 0 && (
            <span className="ml-auto rounded-full bg-mark px-2 text-sm font-bold text-mark-ink">
              {badge}
              <span className="sr-only"> unread</span>
            </span>
          )}
        </>
      )}
    </NavLink>
  )
}

export default function Sidebar({ open, onNavigate }) {
  const { can, user } = useAuth()
  const unread = useStaffUnread(can(TEACHING))
  const named = (i) => (user.role === 'TEACHER' && i.teacherLabel ? { ...i, label: i.teacherLabel } : i)
  const groups = navGroups
    .map((g) => ({ ...g, items: g.items.filter((i) => can(i.roles)).map(named) }))
    .filter((g) => g.items.length > 0)
  return (
    <aside
      id="sidebar"
      aria-label="Main menu"
      className={`drawer fixed inset-y-0 left-0 z-40 flex w-72 flex-col overflow-y-auto bg-board px-4 py-5 lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:translate-x-0 lg:visible ${
        open ? 'translate-x-0' : '-translate-x-full invisible'
      }`}
    >
      <Logo />
      <nav className="mt-8 flex-1 space-y-6">
        {groups.map((group) => (
          <div key={group.label}>
            <p className="px-3 pb-1 text-sm text-chalk-muted">{group.label}</p>
            <ul className="space-y-0.5">
              {group.items.map((item) => (
                <li key={item.to}>
                  <Item item={item} onNavigate={onNavigate} badge={item.to === '/staff-messages' ? unread : 0} />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className="mt-6 space-y-0.5 border-t border-chalk/15 pt-4">
        {can(settingsItem.roles) && <Item item={settingsItem} onNavigate={onNavigate} />}
        <a
          href="/accounts/login/"
          className="block rounded-md px-3 py-2 text-sm text-chalk-muted no-underline hover:text-chalk"
        >
          Open the current version
        </a>
      </div>
    </aside>
  )
}
