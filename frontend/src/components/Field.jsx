// Form fields with a visible label, an optional hint and an error message that screen readers announce.

const box = (error) =>
  `w-full rounded-lg border bg-surface px-3 py-2 text-ink placeholder:text-muted ${error ? 'border-alert' : 'border-rule'}`

function Wrap({ name, label, optional, hint, error, className = '', children }) {
  return (
    <div className={className}>
      <label htmlFor={name} className="mb-1 block font-semibold">
        {label}
        {optional && <span className="ml-1.5 text-sm font-normal text-muted">optional</span>}
      </label>
      {children}
      {hint && !error && (
        <p id={`${name}-hint`} className="mt-1 text-sm text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${name}-error`} className="mt-1 text-sm font-bold text-alert">
          {error}
        </p>
      )}
    </div>
  )
}

const describedBy = (name, hint, error) => (error ? `${name}-error` : hint ? `${name}-hint` : undefined)

export function TextField({ name, label, value, onChange, error, hint, optional, className, type = 'text', ...rest }) {
  return (
    <Wrap {...{ name, label, optional, hint, error, className }}>
      <input
        id={name}
        name={name}
        type={type}
        value={value}
        onChange={(e) => onChange(name, e.target.value)}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy(name, hint, error)}
        className={box(error)}
        {...rest}
      />
    </Wrap>
  )
}

export function SelectField({ name, label, value, onChange, error, hint, optional, className, options, placeholder = 'Choose one' }) {
  return (
    <Wrap {...{ name, label, optional, hint, error, className }}>
      <select
        id={name}
        name={name}
        value={value}
        onChange={(e) => onChange(name, e.target.value)}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy(name, hint, error)}
        className={box(error)}
      >
        <option value="">{optional ? 'Not recorded' : placeholder}</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </Wrap>
  )
}

export function TextAreaField({ name, label, value, onChange, error, hint, optional, className, rows = 3 }) {
  return (
    <Wrap {...{ name, label, optional, hint, error, className }}>
      <textarea
        id={name}
        name={name}
        rows={rows}
        value={value}
        onChange={(e) => onChange(name, e.target.value)}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy(name, hint, error)}
        className={box(error)}
      />
    </Wrap>
  )
}

export function Section({ title, children }) {
  return (
    <fieldset className="rounded-xl border border-rule bg-surface p-5">
      <legend className="px-1 font-display text-xl font-semibold">{title}</legend>
      <div className="mt-2 grid gap-4 sm:grid-cols-2">{children}</div>
    </fieldset>
  )
}
