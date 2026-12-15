// Talks to the Django JSON endpoints under /api/. Uses the signed-in session cookie
// and sends Django's CSRF token on every change.

function csrfToken() {
  const match = document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)
  return match ? decodeURIComponent(match[1]) : ''
}

export async function api(path, { method = 'GET', body } = {}) {
  const isForm = body instanceof FormData // file uploads: the browser sets the content type itself
  let res
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        ...(body && !isForm ? { 'Content-Type': 'application/json' } : {}),
        ...(method === 'GET' ? {} : { 'X-CSRFToken': csrfToken() }),
      },
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    })
  } catch {
    const err = new Error('Could not reach the server. Check your internet connection and try again.')
    err.status = 0
    throw err
  }

  let data = null
  try {
    data = await res.json()
  } catch {
    /* not JSON */
  }

  if (!res.ok) {
    const fallback =
      res.status === 403
        ? 'Your page has expired. Refresh it and try again.'
        : 'Something went wrong on the server. Try again in a moment.'
    const err = new Error(data?.error || fallback)
    err.status = res.status
    err.errors = data?.errors // field-by-field problems, when the server sends them
    throw err
  }
  return data
}
