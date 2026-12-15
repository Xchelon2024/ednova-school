import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api } from '../lib/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  // status: loading, authed, anon, or error (server not reachable)
  const [state, setState] = useState({ status: 'loading', user: null })

  const fetchMe = useCallback(
    () =>
      api('/auth/me/')
        .then((d) => setState({ status: d.user ? 'authed' : 'anon', user: d.user }))
        .catch(() => setState({ status: 'error', user: null })),
    [],
  )

  useEffect(() => {
    fetchMe()
  }, [fetchMe])

  const reload = useCallback(() => {
    setState({ status: 'loading', user: null })
    fetchMe()
  }, [fetchMe])

  const login = useCallback(async (loginName, password) => {
    const d = await api('/auth/login/', { method: 'POST', body: { login: loginName, password } })
    setState({ status: 'authed', user: d.user })
    return d.user
  }, [])

  const logout = useCallback(async () => {
    try {
      await api('/auth/logout/', { method: 'POST' })
    } finally {
      setState({ status: 'anon', user: null })
    }
  }, [])

  // can(roles): true when nobody is restricted (no list) or the user's role is in the list.
  const can = useCallback(
    (roles) => {
      const { user } = state
      if (!user) return false
      if (!roles || user.isSuperuser) return true
      return roles.includes(user.role)
    },
    [state],
  )

  const value = useMemo(() => ({ ...state, login, logout, can, reload }), [state, login, logout, can, reload])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
