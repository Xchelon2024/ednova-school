// Small charts drawn with plain SVG and HTML, so there is nothing extra to install.

// A tiny trend line for stat tiles.
export function Sparkline({ data, className = '' }) {
  const w = 72
  const h = 28
  const min = Math.min(...data)
  const max = Math.max(...data)
  const span = max - min || 1
  const pts = data.map((v, i) => [3 + (i * (w - 6)) / (data.length - 1), 4 + (1 - (v - min) / span) * (h - 8)])
  const [lx, ly] = pts[pts.length - 1]
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className={className} aria-hidden="true">
      <polyline
        points={pts.map((p) => p.join(',')).join(' ')}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx={lx} cy={ly} r="3.5" fill="currentColor" />
    </svg>
  )
}

// A line over several days with a dashed target. The line does not start at zero,
// so the axis labels are always shown.
export function LineChart({ data, min, max, ticks, target, targetLabel, unit = '%', description }) {
  const W = 240
  const H = 98
  const x0 = 28
  const plotW = W - x0 - 4
  const top = 8
  const bottom = 90
  const x = (i) => x0 + ((i + 0.5) * plotW) / data.length
  const y = (v) => top + (1 - (v - min) / (max - min)) * (bottom - top)
  const line = data.map((d, i) => `${x(i)},${y(d.value)}`).join(' ')
  const area = `${x(0)},${bottom} ${line} ${x(data.length - 1)},${bottom}`
  const last = data.length - 1
  return (
    <div className="max-w-md">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={description} className="block w-full">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={x0} x2={W - 4} y1={y(t)} y2={y(t)} stroke="var(--rule)" strokeWidth="1" />
            <text x={x0 - 6} y={y(t) + 3.5} textAnchor="end" fontSize="9.5" fill="var(--muted)">
              {t}
            </text>
          </g>
        ))}
        {target != null && (
          <g>
            <line
              x1={x0}
              x2={W - 4}
              y1={y(target)}
              y2={y(target)}
              stroke="var(--muted)"
              strokeWidth="1.5"
              strokeDasharray="6 4"
            />
            <text x={x0 + 4} y={y(target) - 5} textAnchor="start" fontSize="9.5" fill="var(--muted)">
              {targetLabel}
            </text>
          </g>
        )}
        <polygon points={area} fill="var(--blue)" opacity="0.1" />
        <polyline points={line} fill="none" stroke="var(--blue)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        {data.map((d, i) => (
          <g key={d.label}>
            <circle cx={x(i)} cy={y(d.value)} r={i === last ? 5 : 4} fill="var(--blue)" stroke="var(--surface)" strokeWidth="2" />
            <circle cx={x(i)} cy={y(d.value)} r="12" fill="transparent">
              <title>{`${d.label}: ${d.value}${unit}`}</title>
            </circle>
          </g>
        ))}
        <text x={x(last)} y={y(data[last].value) + 18} textAnchor="middle" fontSize="11" fontWeight="700" fill="var(--ink)">
          {data[last].value}
          {unit}
        </text>
      </svg>
      <div className="grid text-sm text-muted" style={{ gridTemplateColumns: `repeat(${data.length}, 1fr)`, paddingLeft: `${(x0 / W) * 100}%` }}>
        {data.map((d) => (
          <span key={d.label} className="text-center">
            {d.label}
          </span>
        ))}
      </div>
    </div>
  )
}

// Horizontal bars that start at zero. The value sits just past the tip of each bar.
export function BarList({ items, max = 100, format = (v) => `${v}%`, reference, tone = 'bg-blue' }) {
  const refLeft = reference ? `${(reference.value / max) * 100}%` : null
  return (
    <div role="list">
      {reference && (
        <div className="grid grid-cols-[3.5rem_1fr] gap-3 pb-1">
          <span />
          <span className="mr-10 h-5">
            <span className="relative block h-5">
              <span className="absolute -translate-x-1/2 whitespace-nowrap text-xs text-muted" style={{ left: refLeft }}>
                {reference.label}
              </span>
            </span>
          </span>
        </div>
      )}
      {items.map((it) => (
        <div key={it.label} role="listitem" className="grid h-10 grid-cols-[3.5rem_1fr] items-center gap-3">
          <span className="font-bold">{it.label}</span>
          <div className="relative mr-10 flex h-full items-center">
            {reference && (
              <span aria-hidden="true" className="absolute inset-y-0 border-l-[1.5px] border-dashed border-muted" style={{ left: refLeft }} />
            )}
            <div
              className={`h-3 rounded-r-[4px] ${tone}`}
              style={{ width: `${(it.value / max) * 100}%` }}
              title={`${it.label}: ${format(it.value)}`}
            />
            <span
              className="tnum absolute whitespace-nowrap"
              style={{ left: `calc(${(it.value / max) * 100}% + 8px)` }}
            >
              {format(it.value)}
            </span>
          </div>
        </div>
      ))}
    </div>
  )
}

// A ring that fills to a percentage, for one share of a whole.
export function Ring({ pct, size = 132, stroke = 14, label }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} role="img" aria-label={label} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeOpacity="0.2" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--mark)"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${(pct / 100) * c} ${c}`}
        />
      </svg>
      <span className="tnum absolute inset-0 flex items-center justify-center font-display text-3xl font-bold">{pct}%</span>
    </div>
  )
}
