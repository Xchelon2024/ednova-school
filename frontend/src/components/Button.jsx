const variants = {
  primary: 'border border-chalk/15 bg-board text-chalk hover:bg-board-deep',
  secondary: 'border border-rule bg-surface text-ink hover:border-muted',
}

// Renders a link by default. Pass as="button" for an action.
export default function Button({ as: Tag = 'a', variant = 'secondary', className = '', ...props }) {
  return (
    <Tag
      className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 font-bold no-underline ${variants[variant]} ${className}`}
      {...props}
    />
  )
}
