import { useState } from 'react'

function initials(name) {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? parts.at(-1)[0] : '')).toUpperCase() || '?'
}

// A student's passport photo, or their initials when there is no photo.
export default function Avatar({ name, src, size = 40 }) {
  const [failed, setFailed] = useState(false)
  const box = { width: size, height: size }
  if (src && !failed) {
    return (
      <img
        src={src}
        alt=""
        style={box}
        className="shrink-0 rounded-full border border-rule object-cover"
        onError={() => setFailed(true)}
      />
    )
  }
  return (
    <span
      aria-hidden="true"
      style={{ ...box, fontSize: size * 0.38 }}
      className="flex shrink-0 items-center justify-center rounded-full bg-rule font-display font-bold text-ink"
    >
      {initials(name)}
    </span>
  )
}
