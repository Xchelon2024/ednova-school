import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, Send } from 'lucide-react'
import Button from '../components/Button'
import { SelectField, TextAreaField, TextField } from '../components/Field'
import { api } from '../lib/api'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../hooks/toastContext'

const when = (iso) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
const tellSidebar = () => window.dispatchEvent(new Event('staff-unread-refresh'))

const chip = (on) =>
  `rounded-full px-3 py-1 font-semibold ${on ? 'bg-board text-chalk' : 'border border-rule bg-surface text-ink hover:border-muted'}`

function Compose({ inbox, onSent, onCancel }) {
  const toast = useToast()
  const { reload } = useAuth()
  const [f, setF] = useState({ targetType: 'teacher', teacherId: '', classArmId: '', subject: '', category: 'GENERAL', body: '' })
  const [busy, setBusy] = useState(false)
  const [confirmAll, setConfirmAll] = useState(false)
  const set = (name, value) => {
    setConfirmAll(false)
    setF((x) => ({ ...x, [name]: value }))
  }

  async function send(e) {
    e.preventDefault()
    if (f.targetType === 'all' && !confirmAll) {
      setConfirmAll(true)
      return
    }
    setBusy(true)
    try {
      const res = await api('/communications/staff/new/', { method: 'POST', body: f })
      toast.success('Message sent', res.message)
      onSent(res)
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error('Message not sent', ex.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={send} className="mt-6 rounded-xl border border-rule bg-surface p-5">
      <h2 className="font-display text-2xl font-bold">New message</h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <SelectField
          name="targetType"
          label="Send to"
          value={f.targetType}
          onChange={set}
          options={[
            { value: 'teacher', label: 'One teacher' },
            { value: 'classArm', label: 'The teachers of one class' },
            { value: 'all', label: 'All teachers' },
          ]}
        />
        {f.targetType === 'teacher' && (
          <SelectField name="teacherId" label="Teacher" value={f.teacherId} onChange={set} placeholder="Choose a teacher" options={inbox.teachers.map((t) => ({ value: t.id, label: `${t.name} (${t.staffId})` }))} />
        )}
        {f.targetType === 'classArm' && (
          <SelectField name="classArmId" label="Class" value={f.classArmId} onChange={set} placeholder="Choose a class" options={inbox.classArms.map((a) => ({ value: a.id, label: a.name }))} />
        )}
        <TextField name="subject" label="Subject" value={f.subject} onChange={set} maxLength={200} required className="sm:col-span-1" />
        <SelectField name="category" label="Kind of message" value={f.category} onChange={set} options={inbox.categories} />
        <TextAreaField name="body" label="Message" value={f.body} onChange={set} rows={5} className="sm:col-span-2" />
      </div>

      {confirmAll && (
        <p role="alert" className="mt-4 rounded-lg border-2 border-alert p-3 text-lg font-bold">
          This goes to all {inbox.teachers.length} teachers. Press Send again to confirm.
        </p>
      )}
      <div className="mt-5 flex flex-wrap gap-3">
        <Button as="button" type="submit" variant="primary" disabled={busy || !f.subject.trim() || !f.body.trim()}>
          <Send size={16} aria-hidden="true" />
          {busy ? 'Sending…' : confirmAll ? 'Yes, send to everyone' : 'Send'}
        </Button>
        <Button as="button" type="button" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}

export default function StaffMessagesPage() {
  const toast = useToast()
  const { reload } = useAuth()
  const [inbox, setInbox] = useState(null)
  const [error, setError] = useState(null)
  const [version, setVersion] = useState(0)
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [selected, setSelected] = useState(null)
  const [thread, setThread] = useState(null)
  const [reply, setReply] = useState('')
  const [sending, setSending] = useState(false)
  const [composing, setComposing] = useState(false)
  const refresh = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    const t = setTimeout(() => setQ(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    let cur = true
    const params = new URLSearchParams({ filter })
    if (q) params.set('q', q)
    api(`/communications/staff/?${params}`)
      .then((d) => {
        if (!cur) return
        setInbox(d)
        setError(null)
      })
      .catch((ex) => {
        if (!cur) return
        if (ex.status === 401) reload()
        else setError(ex.message)
      })
    return () => {
      cur = false
    }
  }, [filter, q, version, reload])

  useEffect(() => {
    const id = setInterval(refresh, 60000)
    return () => clearInterval(id)
  }, [refresh])

  useEffect(() => {
    if (!selected) return
    let cur = true
    api(`/communications/staff/${selected}/`)
      .then((d) => {
        if (!cur) return
        setThread(d.thread)
        tellSidebar()
        refresh()
      })
      .catch((ex) => cur && toast.error('Could not open the conversation', ex.message))
    return () => {
      cur = false
    }
  }, [selected, refresh, toast])

  async function sendReply(e) {
    e.preventDefault()
    if (!reply.trim()) return
    setSending(true)
    try {
      const d = await api(`/communications/staff/${thread.id}/`, { method: 'POST', body: { body: reply } })
      setThread(d.thread)
      setReply('')
      toast.success('Reply sent')
      refresh()
    } catch (ex) {
      if (ex.status === 401) return reload()
      toast.error('Reply not sent', ex.message)
    } finally {
      setSending(false)
    }
  }

  async function toggle() {
    try {
      const d = await api(`/communications/staff/${thread.id}/toggle-status/`, { method: 'POST' })
      setThread(d.thread)
      toast.success(d.message)
      refresh()
    } catch (ex) {
      toast.error('Could not change the conversation', ex.message)
    }
  }

  const isOffice = inbox?.isOffice
  const open = (id) => {
    setThread(null)
    setReply('')
    setSelected(id)
  }

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-4xl font-bold">Staff messages</h1>
          {inbox && (
            <p className="mt-2 text-muted">
              {inbox.unreadCount ? <b className="text-ink">{inbox.unreadCount} unread</b> : 'Nothing unread'}
              {isOffice ? ' · messages between the school office and teachers' : ' · messages from the school office'}
            </p>
          )}
        </div>
        {isOffice && !composing && (
          <Button as="button" variant="primary" onClick={() => setComposing(true)}>
            New message
          </Button>
        )}
      </div>

      {error && (
        <p role="alert" className="mt-6 font-bold text-alert">
          {error}
        </p>
      )}
      {!inbox && !error && (
        <p className="mt-6 text-muted" role="status">
          Loading
        </p>
      )}

      {isOffice && composing && (
        <Compose
          inbox={inbox}
          onCancel={() => setComposing(false)}
          onSent={(res) => {
            setComposing(false)
            refresh()
            if (res.thread) open(res.thread.id)
          }}
        />
      )}

      {inbox && (
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <section aria-label="Conversations" className={`${selected ? 'hidden lg:block' : ''}`}>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Show">
              {[
                ['all', 'All'],
                ['unread', 'Unread'],
                ['open', 'Open'],
                ['closed', 'Closed'],
              ].map(([v, l]) => (
                <button key={v} type="button" aria-pressed={filter === v} onClick={() => setFilter(v)} className={chip(filter === v)}>
                  {l}
                </button>
              ))}
            </div>
            {isOffice && (
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                aria-label="Search messages"
                placeholder="Search by teacher or subject"
                className="mt-3 w-full rounded-lg border border-rule bg-surface px-3 py-2 text-ink placeholder:text-muted"
              />
            )}

            {inbox.threads.length === 0 ? (
              <p className="mt-6 rounded-lg border border-rule bg-surface p-4 text-muted">
                {filter === 'all' && !q
                  ? isOffice
                    ? 'No messages yet. Press New message to write to a teacher or to all teachers.'
                    : 'No messages from the school office yet.'
                  : 'No conversations match this view.'}
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-rule overflow-hidden rounded-xl border border-rule bg-surface">
                {inbox.threads.map((t) => (
                  <li key={t.id}>
                    <button type="button" onClick={() => open(t.id)} aria-current={t.id === selected} className={`block w-full p-4 text-left hover:bg-paper ${t.id === selected ? 'bg-paper' : ''}`}>
                      <span className="flex items-start justify-between gap-3">
                        <span className={`min-w-0 ${t.isRead ? '' : 'font-bold'}`}>
                          {!t.isRead && (
                            <>
                              <span aria-hidden="true" className="mr-2 inline-block size-2.5 rounded-full bg-blue" />
                              <span className="sr-only">Unread: </span>
                            </>
                          )}
                          {t.subject}
                        </span>
                        <span className="shrink-0 text-sm text-muted">{when(t.updatedAt)}</span>
                      </span>
                      <span className="mt-1 block text-sm text-muted">
                        {isOffice ? (t.sentTo > 1 ? `Sent to ${t.sentTo} teachers` : t.teacher.name) : t.categoryLabel}
                        {t.isClosed ? ' · Closed' : ''}
                      </span>
                      {t.lastMessage && <span className="mt-1 block truncate text-sm">{t.lastMessage}</span>}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-label="Conversation" className={`${selected ? '' : 'hidden lg:block'}`}>
            {!selected && <p className="rounded-xl border border-rule bg-surface p-6 text-muted">Choose a conversation to read it and reply.</p>}
            {selected && (
              <div className="rounded-xl border border-rule bg-surface p-5">
                <button type="button" onClick={() => setSelected(null)} className="mb-3 inline-flex items-center gap-1.5 font-bold text-blue underline underline-offset-2 lg:hidden">
                  <ArrowLeft size={16} aria-hidden="true" /> All messages
                </button>
                {!thread ? (
                  <p className="text-muted" role="status">
                    Loading
                  </p>
                ) : (
                  <>
                    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-rule pb-4">
                      <div>
                        <h2 className="font-display text-2xl font-bold">{thread.subject}</h2>
                        <p className="mt-1 text-muted">
                          {isOffice ? `${thread.teacher.name} (${thread.teacher.staffId}) · ` : ''}
                          {thread.categoryLabel}
                          {thread.isClosed ? ' · Closed' : ''}
                        </p>
                      </div>
                      {isOffice && (
                        <Button as="button" onClick={toggle}>
                          {thread.isClosed ? 'Reopen' : 'Close conversation'}
                        </Button>
                      )}
                    </div>

                    <ul className="mt-4 space-y-3">
                      {thread.messages.map((m) => (
                        <li key={m.id} className={`max-w-[92%] rounded-xl p-3 ${m.isMine ? 'ml-auto bg-board text-chalk' : 'border border-rule bg-paper'}`}>
                          <p className={`text-sm ${m.isMine ? 'text-chalk-muted' : 'text-muted'}`}>
                            <b>{m.isMine ? 'You' : m.fromOffice ? `${m.senderName} (school office)` : m.senderName}</b> · {when(m.createdAt)}
                          </p>
                          <p className="mt-1 whitespace-pre-wrap">{m.body}</p>
                        </li>
                      ))}
                    </ul>

                    {thread.isClosed ? (
                      <p className="mt-4 rounded-lg border border-rule p-3 text-muted">This conversation is closed.{isOffice ? ' Press Reopen to continue it.' : ''}</p>
                    ) : (
                      <form onSubmit={sendReply} className="mt-4 border-t border-rule pt-4">
                        <TextAreaField name="reply" label="Your reply" value={reply} onChange={(_, v) => setReply(v)} rows={3} />
                        <Button as="button" type="submit" variant="primary" className="mt-3" disabled={sending || !reply.trim()}>
                          <Send size={16} aria-hidden="true" />
                          {sending ? 'Sending…' : 'Send reply'}
                        </Button>
                      </form>
                    )}
                  </>
                )}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  )
}
