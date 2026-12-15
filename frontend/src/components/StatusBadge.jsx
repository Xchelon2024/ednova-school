import { STATUS } from '../lib/attendance'

export default function StatusBadge({ status }) {
  const s = STATUS[status]
  if (!s) return null
  return (
    <span className={`inline-flex items-center gap-1 font-semibold ${s.text}`}>
      <s.Icon size={14} aria-hidden="true" />
      {s.label}
    </span>
  )
}
