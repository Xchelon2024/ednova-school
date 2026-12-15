import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { Eye, EyeOff } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { Splash } from '../auth/Guards'

export default function Login() {
  const { status, login } = useAuth()
  const location = useLocation()
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const from = location.state?.from && location.state.from !== '/login' ? location.state.from : '/'
  if (status === 'loading') return <Splash />
  if (status === 'authed') return <Navigate to={from} replace />

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(name, password)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  const field =
    'h-11 w-full rounded-lg border border-rule bg-surface px-3 text-ink placeholder:text-muted'

  return (
    <div className="grid min-h-screen lg:grid-cols-[minmax(0,5fr)_minmax(0,4fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-board p-12 text-chalk lg:flex">
        <div className="flex items-center gap-3">
          <svg width="40" height="40" viewBox="0 0 34 34" aria-hidden="true">
            <rect width="34" height="34" rx="8" fill="#e9f2ed" />
            <rect x="8" y="21" width="18" height="5" rx="1.5" fill="#ffe14d" />
            <path d="M9 9h16M9 15h16" stroke="#0f3b2e" strokeWidth="2.4" strokeLinecap="round" />
            <path d="M12 9v17" stroke="#e0484b" strokeWidth="1.6" />
          </svg>
          <span className="font-display text-2xl font-bold">EdNova</span>
        </div>
        <div>
          <p className="font-display text-5xl font-bold leading-[1.05]">Registers, results and fees, all in one place.</p>
          <p className="mt-5 max-w-md text-lg text-chalk-muted">
            Log in with the username or email your school gave you.
          </p>
        </div>
        <p className="text-chalk-muted">School management system</p>
      </aside>

      <main className="flex items-center justify-center p-6 sm:p-12">
        <form onSubmit={submit} className="w-full max-w-sm" noValidate>
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <span className="font-display text-2xl font-bold">EdNova</span>
          </div>
          <h1 className="text-4xl font-bold">Log in</h1>

          {error && (
            <p role="alert" className="mt-6 rounded-lg border border-alert/40 bg-alert/10 px-4 py-3 font-bold text-alert">
              {error}
            </p>
          )}

          <label htmlFor="login" className="mt-6 block font-bold">
            Username or email
          </label>
          <input
            id="login"
            name="login"
            type="text"
            autoComplete="username"
            autoFocus
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className={`${field} mt-1.5`}
          />

          <label htmlFor="password" className="mt-5 block font-bold">
            Password
          </label>
          <div className="relative mt-1.5">
            <input
              id="password"
              name="password"
              type={show ? 'text' : 'password'}
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={`${field} pr-12`}
            />
            <button
              type="button"
              onClick={() => setShow((v) => !v)}
              aria-label={show ? 'Hide password' : 'Show password'}
              className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-muted hover:text-ink"
            >
              {show ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
            </button>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="mt-7 h-11 w-full rounded-lg border border-chalk/15 bg-board font-bold text-chalk hover:bg-board-deep disabled:opacity-60"
          >
            {busy ? 'Logging in…' : 'Log in'}
          </button>

          <p className="mt-6 text-muted">Forgot your password? Ask the school office to reset it for you.</p>
        </form>
      </main>
    </div>
  )
}
