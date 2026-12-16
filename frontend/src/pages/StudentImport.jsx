import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ArrowLeft, CheckCircle2, Download, TriangleAlert } from 'lucide-react'
import Button from '../components/Button'
import { SelectField } from '../components/Field'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'

const REQUIRED = 'first_name, last_name, email, date_of_birth, gender, address, guardian_name, guardian_phone, guardian_relationship'

function RowList({ rows }) {
  return (
    <ul className="divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
      {rows.map((r) => (
        <li key={r.row} className="grid grid-cols-[3rem_1fr] gap-x-3 px-4 py-3 sm:grid-cols-[3rem_minmax(0,1fr)_minmax(0,2fr)]">
          <span className="tnum text-sm text-muted">Row {r.row}</span>
          <span className="min-w-0">
            <span className="block font-bold">{r.name}</span>
            <span className="block text-sm text-muted [overflow-wrap:anywhere]">{r.email || 'No email'}</span>
          </span>
          <span className="col-span-2 mt-1 sm:col-span-1 sm:mt-0">
            {r.ok ? (
              <span className="inline-flex items-center gap-1.5 font-semibold text-ok">
                <CheckCircle2 size={16} aria-hidden="true" />
                Ready to import
              </span>
            ) : (
              <span className="flex items-start gap-1.5 text-alert">
                <TriangleAlert size={16} className="mt-1 shrink-0" aria-hidden="true" />
                <span>
                  <span className="font-bold">Will be skipped</span>
                  {r.errors.map((m) => (
                    <span key={m} className="block">
                      {m}
                    </span>
                  ))}
                </span>
              </span>
            )}
          </span>
        </li>
      ))}
    </ul>
  )
}

export default function StudentImport() {
  const { reload } = useAuth()
  const toast = useToast()
  const [options, setOptions] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [classId, setClassId] = useState('')
  const [armId, setArmId] = useState('')
  const [file, setFile] = useState(null)
  const [step, setStep] = useState('pick') // pick, preview, done
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState(null)
  const [result, setResult] = useState(null)
  const [onlyProblems, setOnlyProblems] = useState(false)

  useEffect(() => {
    let current = true
    api('/students/form-options/')
      .then((d) => current && setOptions(d))
      .catch((ex) => current && (ex.status === 401 ? reload() : setLoadError(ex.message)))
    return () => {
      current = false
    }
  }, [reload])

  const cls = options?.classes.find((c) => String(c.id) === classId)
  const armName = cls?.arms.find((a) => String(a.id) === armId)?.name
  const session = options?.sessions.find((s) => s.isCurrent)

  function formData() {
    const fd = new FormData()
    fd.append('academic_class', classId)
    fd.append('class_arm', armId)
    fd.append('file', file)
    return fd
  }

  async function run(path, onOk) {
    setBusy(true)
    setError('')
    try {
      onOk(await api(path, { method: 'POST', body: formData() }))
    } catch (ex) {
      if (ex.status === 401) return reload()
      setError(ex.message)
      toast.error('Something went wrong', ex.message)
    } finally {
      setBusy(false)
    }
  }

  const check = (e) => {
    e.preventDefault()
    if (!classId || !armId) return setError('Choose the class and arm these students are joining.')
    if (!file) return setError('Choose a spreadsheet to upload.')
    setOnlyProblems(false)
    run('/students/bulk/preview/', (d) => {
      setPreview(d)
      setStep('preview')
    })
  }

  const doImport = () =>
    run('/students/bulk/import/', (d) => {
      const n = d.imported
      const left = d.skipped.length
      toast.success(
        `${n} ${n === 1 ? 'student' : 'students'} imported`,
        left ? `${left} ${left === 1 ? 'row was' : 'rows were'} skipped. The list below says why.` : 'Every row was imported.',
      )
      setResult(d)
      setStep('done')
    })

  const startOver = () => {
    setStep('pick')
    setPreview(null)
    setResult(null)
    setFile(null)
    setError('')
  }

  const back = (
    <Link to="/students" className="mb-5 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2">
      <ArrowLeft size={16} aria-hidden="true" />
      All students
    </Link>
  )

  return (
    <div className="max-w-4xl">
      {back}
      <h1 className="text-4xl font-bold">Import students</h1>
      <p className="mt-2 max-w-2xl text-muted">
        Add many students at once from an Excel or CSV file. You see a check of every row before anything is saved.
      </p>

      {loadError && <p role="alert" className="mt-6 text-alert">{loadError}</p>}
      {!options && !loadError && <p className="mt-6 text-muted" role="status">Loading</p>}

      {options && error && (
        <p role="alert" className="mt-6 rounded-lg border border-alert p-3 font-semibold text-alert">
          {error}
        </p>
      )}

      {options && step === 'pick' && (
        <form onSubmit={check} noValidate className="mt-6 space-y-5">
          <div className="grid gap-4 rounded-xl border border-rule bg-surface p-5 sm:grid-cols-2">
            <SelectField
              name="academic_class"
              label="Class"
              value={classId}
              onChange={(_, v) => {
                setClassId(v)
                setArmId('')
              }}
              options={options.classes.map((c) => ({ value: String(c.id), label: c.name }))}
              hint={session ? `Students join the current session, ${session.name}.` : undefined}
            />
            <SelectField
              name="class_arm"
              label="Arm"
              value={armId}
              onChange={(_, v) => setArmId(v)}
              placeholder={classId ? 'Choose one' : 'Choose a class first'}
              options={(cls?.arms ?? []).map((a) => ({ value: String(a.id), label: a.name }))}
            />
            <div className="sm:col-span-2">
              <label htmlFor="file" className="mb-1 block font-semibold">
                Spreadsheet
              </label>
              <input
                id="file"
                type="file"
                accept=".csv,.xlsx"
                onChange={(e) => setFile(e.target.files[0] ?? null)}
                className="max-w-full text-sm"
              />
              <p className="mt-2 text-sm text-muted">Excel (.xlsx) or CSV, up to 1,000 students and 5 MB.</p>
            </div>
          </div>

          <div className="rounded-xl border border-rule bg-surface p-5">
            <h2 className="text-xl font-semibold">What the file needs</h2>
            <p className="mt-2">
              The first row holds column names. These columns are required: <span className="font-semibold [overflow-wrap:anywhere]">{REQUIRED}</span>.
            </p>
            <p className="mt-2 text-muted">
              Optional columns: state_of_origin, local_government, blood_group, genotype, religion, guardian_email, guardian_address. Write dates as 2012-05-14 or 14/05/2012.
            </p>
            <Button href="/students/bulk-upload/template/" download className="mt-4">
              <Download size={16} aria-hidden="true" />
              Download the template
            </Button>
          </div>

          <Button as="button" type="submit" variant="primary" disabled={busy} className="disabled:opacity-60">
            {busy ? 'Checking the file' : 'Check the file'}
          </Button>
        </form>
      )}

      {step === 'preview' && preview && (
        <div className="mt-6" aria-busy={busy}>
          <p className="text-lg">
            <span className="tnum font-bold text-ok">{preview.okCount} ready</span>
            {preview.errorCount > 0 && (
              <>
                , <span className="tnum font-bold text-alert">{preview.errorCount} with problems</span>
              </>
            )}
            . Class: <span className="font-bold">{cls?.name} {armName}</span>.
          </p>
          {preview.errorCount > 0 && (
            <p className="mt-2 max-w-2xl text-muted">
              Rows with problems are skipped. Fix them in your spreadsheet and upload just those rows afterwards. Students who are already imported are flagged as existing, so don’t upload them again.
            </p>
          )}

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button as="button" type="button" variant="primary" disabled={busy || preview.okCount === 0} onClick={doImport} className="disabled:opacity-50">
              {busy ? 'Importing' : preview.okCount === 0 ? 'Nothing to import' : `Import ${preview.okCount} student${preview.okCount === 1 ? '' : 's'}`}
            </Button>
            <Button as="button" type="button" onClick={startOver} disabled={busy}>
              Choose a different file
            </Button>
            {preview.errorCount > 0 && preview.okCount > 0 && (
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
                Show only rows with problems
              </label>
            )}
          </div>

          <div className="mt-4">
            <RowList rows={onlyProblems ? preview.rows.filter((r) => !r.ok) : preview.rows} />
          </div>
        </div>
      )}

      {step === 'done' && result && (
        <div className="mt-6 space-y-4">
          <div role="status" className="rounded-xl border border-ok p-5">
            <p className="flex items-center gap-2 text-xl font-bold text-ok">
              <CheckCircle2 size={22} aria-hidden="true" />
              {result.imported} student{result.imported === 1 ? '' : 's'} imported into {cls?.name} {armName}
            </p>
            <p className="mt-2">
              Each one has a registration number and login, and is signed up for the subjects in their class. They use the default student password and are asked to choose their own after logging in.
            </p>
          </div>
          {result.skipped.length > 0 && (
            <div>
              <h2 className="text-xl font-semibold">{result.skipped.length} skipped</h2>
              <div className="mt-2">
                <RowList rows={result.skipped.map((s) => ({ ...s, email: '', ok: false }))} />
              </div>
            </div>
          )}
          <div className="flex flex-wrap gap-3">
            <Button as={Link} to={`/students?class=${classId}`} variant="primary">
              See {cls?.name} students
            </Button>
            <Button as="button" type="button" onClick={startOver}>
              Import another file
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
