import { Link } from 'react-router'
import { ArrowDown, ArrowUp, Minus } from 'lucide-react'
import { Sparkline } from './charts'

const tones = {
  plain: 'border border-rule bg-surface text-ink',
  board: 'bg-board text-chalk',
  mark: 'bg-mark text-mark-ink',
}

// A dashboard card. `span` carries the grid classes that set its size.
export function Card({ title, link, tone = 'plain', span = '', children, className = '', ...rest }) {
  const dark = tone === 'board'
  return (
    <section
      aria-label={title}
      className={`flex flex-col rounded-xl p-5 ${tones[tone]} ${span} ${className}`}
      {...rest}
    >
      {(title || link) && (
        <header className="mb-4 flex items-baseline justify-between gap-3">
          <h2 className="text-lg font-semibold">{title}</h2>
          {link &&
            (link.to ? (
              <Link to={link.to} className={`shrink-0 text-sm font-bold underline underline-offset-2 ${dark ? 'text-chalk' : 'text-blue'}`}>
                {link.label}
              </Link>
            ) : (
              <a
                href={link.href}
                className={`shrink-0 text-sm font-bold underline underline-offset-2 ${dark ? 'text-chalk' : 'text-blue'}`}
              >
                {link.label}
              </a>
            ))}
        </header>
      )}
      {children}
    </section>
  )
}

const deltaStyle = {
  good: { Icon: ArrowUp, cls: 'text-ok' },
  bad: { Icon: ArrowDown, cls: 'text-alert' },
  flat: { Icon: Minus, cls: 'text-muted' },
}

// One headline number: label, value, a note with an arrow and words, and an optional trend line.
export function StatTile({ label, value, unit, note, trend, tone = 'plain', spark, span = '' }) {
  const onColour = tone !== 'plain'
  const d = deltaStyle[trend] ?? deltaStyle.flat
  const noteColour = onColour ? 'text-current opacity-80' : d.cls
  return (
    <div className={`flex min-h-36 flex-col justify-between rounded-xl p-4 ${tones[tone]} ${span}`}>
      <div className="flex items-start justify-between gap-2">
        <p className={onColour ? 'opacity-80' : 'text-muted'}>{label}</p>
        {spark && <Sparkline data={spark} className={`hidden sm:block ${onColour ? 'text-current' : 'text-blue'}`} />}
      </div>
      <div>
        <p className="tnum font-display text-3xl font-bold leading-none sm:text-4xl">
          {value}
          {unit && <span className={`ml-1.5 text-lg font-semibold ${onColour ? 'opacity-80' : 'text-muted'}`}>{unit}</span>}
        </p>
        <p className={`mt-2 flex items-center gap-1 text-sm ${noteColour}`}>
          {!onColour && trend && <d.Icon size={14} aria-hidden="true" />}
          <span className={!onColour && trend ? 'font-bold' : ''}>{note}</span>
        </p>
      </div>
    </div>
  )
}
