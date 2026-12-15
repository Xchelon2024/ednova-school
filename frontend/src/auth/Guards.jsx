import { Navigate, Outlet, useLocation } from 'react-router'
import Button from '../components/Button'
import { useAuth } from './AuthContext'

function Centered({ children }) {
  return <div className="flex min-h-screen items-center justify-center bg-paper p-6">{children}</div>
}

export function Splash() {
  return (
    <Centered>
      <p className="text-muted" role="status">
        Loading EdNova
      </p>
    </Centered>
  )
}

function ConnectionProblem() {
  const { reload } = useAuth()
  return (
    <Centered>
      <div className="max-w-md">
        <h1 className="text-3xl font-bold">Can't reach the server</h1>
        <p className="mt-3">Check your internet connection, then try again.</p>
        <Button as="button" type="button" variant="primary" className="mt-6" onClick={reload}>
          Try again
        </Button>
      </div>
    </Centered>
  )
}

// Everything behind the login screen.
export function RequireAuth() {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <Splash />
  if (status === 'error') return <ConnectionProblem />
  if (status === 'anon') return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Outlet />
}

// A page only some roles may open.
export function RequireRole({ roles, page, children }) {
  const { user, can } = useAuth()
  if (can(roles)) return children
  return (
    <div className="max-w-xl">
      <h1 className="text-4xl font-bold">You don't have access to this page</h1>
      <p className="mt-3 text-lg">
        {page ? `${page} isn't` : 'This page isn’t'} available to the {user.roleLabel} role. If you need it, ask the school
        office.
      </p>
      <Button as="a" href="/app/" variant="primary" className="mt-6">
        Go to the dashboard
      </Button>
    </div>
  )
}
