import { useState } from 'react'
import { useNavigate } from 'react-router'
import Button from '../components/Button'
import { TextField } from '../components/Field'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'
import { api } from '../lib/api'

const EMPTY = { old_password: '', new_password1: '', new_password2: '' }

export default function ChangePassword() {
  const { user, reload } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [values, setValues] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [show, setShow] = useState(false)
  const [saving, setSaving] = useState(false)

  if (user.canChangePassword === false) {
    return <p className="text-muted">You sign in with Google, so there is no school password to change.</p>
  }

  const set = (name, value) => {
    setValues((v) => ({ ...v, [name]: value }))
    setErrors((e) => ({ ...e, [name]: undefined }))
  }
  const field = (name) => ({
    name,
    value: values[name],
    onChange: set,
    error: errors[name]?.join(' '),
    type: show ? 'text' : 'password',
    required: true,
  })

  async function submit(e) {
    e.preventDefault()
    setSaving(true)
    try {
      await api('/auth/change-password/', { method: 'POST', body: values })
      toast.success('Password changed', 'Use your new password the next time you log in.')
      navigate('/')
      reload() // clears the "choose your own password" notice
    } catch (ex) {
      if (ex.status === 401) return reload()
      setSaving(false)
      setErrors(ex.errors ?? {})
      toast.error('Password not changed', ex.message)
    }
  }

  return (
    <form onSubmit={submit} className="max-w-md space-y-4">
      <h1 className="text-4xl font-bold">Change password</h1>
      <TextField {...field('old_password')} label="Current password" autoComplete="current-password" />
      <TextField {...field('new_password1')} label="New password" autoComplete="new-password" hint="At least 8 characters. Avoid common words and all numbers." />
      <TextField {...field('new_password2')} label="Type the new password again" autoComplete="new-password" />
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} className="size-4" />
        Show passwords
      </label>
      <Button as="button" type="submit" variant="primary" disabled={saving} className="disabled:opacity-60">
        {saving ? 'Saving' : 'Change password'}
      </Button>
    </form>
  )
}
