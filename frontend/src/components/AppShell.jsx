import { useEffect, useState } from 'react'
import { Outlet } from 'react-router'
import { Menu, Moon, Search, Sun } from 'lucide-react'
import Sidebar from './Sidebar'
import CommandPalette from './CommandPalette'
import UserMenu from './UserMenu'
import { useAuth } from '../auth/AuthContext'
import { useTheme } from '../hooks/useTheme'
import { term } from '../data/sample'

const shortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘K' : 'Ctrl K'

export default function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [paletteOpen, setPaletteOpen] = useState(false)
  const { theme, toggle } = useTheme()
  const { user } = useAuth()

  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen((v) => !v)
      } else if (e.key === 'Escape') {
        setMenuOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const nextTheme = theme === 'dark' ? 'light' : 'dark'

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <Sidebar open={menuOpen} onNavigate={() => setMenuOpen(false)} />
      {menuOpen && (
        <div className="fixed inset-0 z-30 bg-black/45 lg:hidden" onClick={() => setMenuOpen(false)} aria-hidden="true" />
      )}

      <div className="min-w-0">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-rule bg-paper/90 px-4 backdrop-blur lg:px-8">
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            aria-controls="sidebar"
            aria-expanded={menuOpen}
            className="-ml-2 rounded-md p-2 text-ink lg:hidden"
          >
            <Menu size={22} aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="flex h-9 min-w-0 max-w-sm flex-1 items-center gap-2 rounded-lg border border-rule bg-surface px-3 text-left text-muted"
          >
            <Search size={16} aria-hidden="true" />
            <span className="truncate">Jump to a page</span>
            <kbd className="ml-auto hidden rounded border border-rule px-1.5 text-xs sm:inline">{shortcut}</kbd>
          </button>

          <div className="ml-auto flex items-center gap-2">
            <span className="hidden text-sm text-muted md:inline">{term}</span>
            <button
              type="button"
              onClick={toggle}
              aria-label={`Switch to ${nextTheme} theme`}
              className="rounded-md p-2 text-ink hover:bg-rule/60"
            >
              {theme === 'dark' ? <Sun size={20} aria-hidden="true" /> : <Moon size={20} aria-hidden="true" />}
            </button>
            <UserMenu />
          </div>
        </header>

        <main className="mx-auto max-w-7xl px-4 py-8 lg:px-8">
          {user.mustChangePassword && (
            <div role="status" className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-mark px-4 py-3 text-mark-ink">
              <p className="font-bold">You are still using the password you were given.</p>
              <a href="/accounts/change-password/" className="font-bold underline underline-offset-2">
                Choose your own password
              </a>
            </div>
          )}
          <Outlet />
        </main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  )
}
