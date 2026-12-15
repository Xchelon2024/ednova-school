import { Link } from 'react-router'
import Button from '../components/Button'

export default function NotFound() {
  return (
    <div className="max-w-xl">
      <h1 className="text-4xl font-bold">This page doesn't exist</h1>
      <p className="mt-3 text-lg">The address may be mistyped, or the page may have moved.</p>
      <Button as={Link} to="/" variant="primary" className="mt-6">
        Go to the dashboard
      </Button>
    </div>
  )
}
