import Button from '../components/Button'

// Stand-in for a module that is still on the current Django pages.
export default function ModulePage({ page }) {
  const Icon = page.icon
  return (
    <div className="max-w-2xl">
      <Icon size={32} className="text-blue" aria-hidden="true" />
      <h1 className="mt-4 text-4xl font-bold">{page.label}</h1>
      <p className="mt-3 text-lg">{page.blurb}</p>

      <p className="mt-8 text-muted">
        This screen is being rebuilt. Until it is ready, use the current {page.label.toLowerCase()} page.
      </p>
      <Button variant="primary" href={page.legacy} className="mt-4">
        Open the current {page.label.toLowerCase()} page
      </Button>

      <h2 className="mt-12 text-2xl font-semibold">What this screen will have</h2>
      <ul className="mt-3 divide-y divide-rule border-y border-rule">
        {page.planned.map((p) => (
          <li key={p} className="py-3">
            {p}
          </li>
        ))}
      </ul>
    </div>
  )
}
