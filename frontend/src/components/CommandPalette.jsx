import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { Search } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { allPages } from '../nav'

export default function CommandPalette({ open, onClose }) {
  return open ? <Palette onClose={onClose} /> : null
}

function Palette({ onClose }) {
  const [query, setQuery] = useState('')
  const [index, setIndex] = useState(0)
  const inputRef = useRef(null)
  const navigate = useNavigate()
  const { can } = useAuth()

  const results = useMemo(() => {
    const q = query.trim().toLowerCase()
    return allPages.filter((p) => can(p.roles) && p.label.toLowerCase().includes(q))
  }, [query, can])

  useEffect(() => {
    const previous = document.activeElement
    inputRef.current?.focus()
    return () => previous?.focus?.()
  }, [])

  const go = (page) => {
    if (!page) return
    onClose()
    navigate(page.to)
  }

  const onKeyDown = (e) => {
    if (e.key === 'Escape') onClose()
    else if (e.key === 'ArrowDown') {
      e.preventDefault()
      setIndex((i) => Math.min(i + 1, results.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setIndex((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      go(results[index])
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/45 px-4 pt-[12vh]"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Jump to a page"
        className="fade-in w-full max-w-lg overflow-hidden rounded-xl border border-rule bg-surface shadow-2xl"
      >
        <div className="flex items-center gap-3 border-b border-rule px-4">
          <Search size={18} className="text-muted" aria-hidden="true" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setIndex(0)
            }}
            onKeyDown={onKeyDown}
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-list"
            aria-activedescendant={results[index] ? `palette-${index}` : undefined}
            placeholder="Jump to a page"
            className="h-12 w-full bg-transparent text-ink outline-none focus-visible:outline-none placeholder:text-muted"
          />
        </div>
        <ul id="palette-list" role="listbox" className="max-h-72 overflow-y-auto p-2">
          {results.length === 0 && <li className="px-3 py-6 text-center text-muted">No page matches "{query}".</li>}
          {results.map((page, i) => {
            const Icon = page.icon
            return (
              <li
                key={page.to}
                id={`palette-${i}`}
                role="option"
                aria-selected={i === index}
                onMouseEnter={() => setIndex(i)}
                onClick={() => go(page)}
                className={`flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 ${
                  i === index ? 'bg-mark text-mark-ink' : 'text-ink'
                }`}
              >
                <Icon size={18} aria-hidden="true" />
                {page.label}
              </li>
            )
          })}
        </ul>
      </div>
    </div>
  )
}
