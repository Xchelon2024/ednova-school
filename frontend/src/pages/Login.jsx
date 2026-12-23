import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { Navigate, useLocation } from 'react-router'
import { Eye, EyeOff } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { Splash } from '../auth/Guards'

const GOOGLE_ERRORS = {
  no_account: 'This Google account is not registered at the school. Ask the school office to add this exact email address to your staff profile.',
  not_staff: 'Students sign in with their username and password, not with Google.',
  cancelled: 'Google sign-in was cancelled. Press the button to try again.',
  state: 'That sign-in took too long or was opened twice. Please press the button and try again.',
  failed: 'Google sign-in did not work. Check your internet and try again.',
  unverified: 'Google says this email address is not verified. Use a verified Google account.',
  inactive: 'This account has been switched off. Please see the school office.',
  duplicate: 'More than one account uses this email. Please see the school office.',
  domain: 'Please use your school Google account, not a personal one.',
  not_configured: 'Google sign-in is not set up yet. Please see the school office.',
}

function GoogleG() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.5 5.4 2.6 13.2l7.9 6.1C12.4 13.6 17.7 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8c4.4-4.1 7.1-10.1 7.1-17.5z" />
      <path fill="#FBBC05" d="M10.5 28.7A14.5 14.5 0 0 1 9.5 24c0-1.6.3-3.2.8-4.7l-7.9-6.1A24 24 0 0 0 0 24c0 3.9.9 7.5 2.6 10.8l7.9-6.1z" />
      <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.5-5.8c-2.1 1.4-4.8 2.3-8.4 2.3-6.3 0-11.6-4.1-13.5-9.8l-7.9 6.1C6.5 42.6 14.6 48 24 48z" />
    </svg>
  )
}

export default function Login() {
  const { status, login, googleEnabled } = useAuth()
  const [params] = useSearchParams()
  const googleError = GOOGLE_ERRORS[params.get('google_error')] || ''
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

          {googleError && !error && (
            <p role="alert" className="mt-6 rounded-lg border-2 border-alert bg-alert/10 px-4 py-4 text-lg font-bold text-alert">
              {googleError}
            </p>
          )}

          {googleEnabled && (
            <>
              <a
                href="/api/auth/google/start/"
                className="mt-8 flex h-12 w-full items-center justify-center gap-3 rounded-lg border border-rule bg-surface font-bold text-ink hover:bg-paper"
              >
                <GoogleG /> Staff: sign in with Google
              </a>
              <p className="mt-8 font-bold">Students</p>
              <p className="text-muted">Use the username and password the school gave you.</p>
            </>
          )}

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
