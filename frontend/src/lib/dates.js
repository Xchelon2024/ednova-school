// Dates travel as plain YYYY-MM-DD text, and are built from local parts so a date never shifts by a day.
export const toIso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export function fromIso(iso) {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export const longDate = (iso) =>
  fromIso(iso).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

export const shortDate = (iso) =>
  fromIso(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })

// The next (dir = 1) or previous (dir = -1) day the school is open, or null at the edge of the term.
export function nextSchoolDay(iso, dir, { start, end, nonSchoolDates }) {
  const d = fromIso(iso)
  for (let i = 0; i < 31; i += 1) {
    d.setDate(d.getDate() + dir)
    const day = toIso(d)
    if (day < start || day > end) return null
    if (d.getDay() !== 0 && d.getDay() !== 6 && !nonSchoolDates.includes(day)) return day
  }
  return null
}
