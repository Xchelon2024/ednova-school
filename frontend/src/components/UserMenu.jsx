import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../auth/AuthContext'

export default function UserMenu() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    const onDown = (e) => {
      if (!ref.current?.contains(e.target)) setOpen(false)
    }
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const initials = user.fullName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('')

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${user.fullName}`}
        className="flex size-9 items-center justify-center rounded-full bg-board font-bold text-chalk"
      >
        {initials}
      </button>
      {open && (
        <div role="menu" className="fade-in absolute right-0 z-40 mt-2 w-64 rounded-xl border border-rule bg-surface p-2 shadow-xl">
          <div className="px-3 py-2">
            <p className="font-bold">{user.fullName}</p>
            <p className="text-muted">{user.roleLabel}</p>
          </div>
          {user.canChangePassword !== false && (
            <Link role="menuitem" to="/change-password" onClick={() => setOpen(false)} className="block rounded-md px-3 py-2 text-ink no-underline hover:bg-paper">
              Change password
            </Link>
          )}
          <button
            role="menuitem"
            type="button"
            onClick={logout}
            className="block w-full rounded-md px-3 py-2 text-left hover:bg-paper"
          >
            Log out
          </button>
        </div>
      )}
    </div>
  )
}
