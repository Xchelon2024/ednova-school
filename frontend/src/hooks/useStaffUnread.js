import { useEffect, useState } from 'react'
import { api } from '../lib/api'

// Number of unread staff messages, for the badge in the menu. Checks every minute,
// when the window regains focus, and when the messages page says something was read.
export function useStaffUnread(enabled) {
  const [count, setCount] = useState(0)
  useEffect(() => {
    if (!enabled) return undefined
    let live = true
    const load = () =>
      api('/communications/staff/unread/')
        .then((d) => live && setCount(d.unread || 0))
        .catch(() => {})
    load()
    const id = setInterval(load, 60000)
    window.addEventListener('staff-unread-refresh', load)
    window.addEventListener('focus', load)
    return () => {
      live = false
      clearInterval(id)
      window.removeEventListener('staff-unread-refresh', load)
      window.removeEventListener('focus', load)
    }
  }, [enabled])
  return enabled ? count : 0
}
