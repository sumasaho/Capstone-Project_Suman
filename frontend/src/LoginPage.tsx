import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from './api'
import { useAuth } from './Auth'
import { Brand } from './Brand'

export function LoginPage() {
  const { signIn, notice } = useAuth()
  const pending = useRef<AbortController | null>(null)
  const passwordInput = useRef<HTMLInputElement>(null)
  const [visible, setVisible] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => () => pending.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current) return

    const fields = new FormData(event.currentTarget)
    const username = String(fields.get('username') ?? '').trim()
    const password = String(fields.get('password') ?? '')
    if (!username || !password) {
      setError('Enter your username and password.')
      return
    }

    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    try {
      await signIn(username, password, controller.signal)
    } catch (reason) {
      if (controller.signal.aborted) return
      const invalid = reason instanceof ApiError && (reason.status === 401 || reason.status === 422)
      setError(invalid
        ? 'Sign-in failed. Check your username and password.'
        : 'Sign-in is unavailable. Check the API connection and try again.')
      if (passwordInput.current) passwordInput.current.value = ''
      setVisible(false)
    } finally {
      pending.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <main className="login-layout">
      <div className="login-hero" aria-hidden="true">
        <Brand />
        <div className="login-network">
          <span /><span /><span /><span /><span />
        </div>
      </div>
      <section className="login-content" aria-labelledby="login-title">
        <form className="login-form" onSubmit={submit} aria-busy={busy}>
          <div className="login-mobile-brand"><Brand /></div>
          <h1 id="login-title">Sign in to NetPulse</h1>
          <p>Use your NetPulse account to access device inventory and alerts.</p>
          {notice && <p className="login-notice" role="status">{notice}</p>}
          <fieldset disabled={busy} className="form-fields">
            <label htmlFor="login-username">Username</label>
            <input id="login-username" name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} required />
            <label htmlFor="login-password">Password</label>
            <div className="password-field">
              <input
                ref={passwordInput}
                id="login-password"
                name="password"
                type={visible ? 'text' : 'password'}
                autoComplete="current-password"
                autoCapitalize="none"
                spellCheck={false}
                required
              />
              <button
                type="button"
                onClick={() => setVisible((value) => !value)}
                aria-label={visible ? 'Hide password' : 'Show password'}
              >
                {visible ? 'Hide' : 'Show'}
              </button>
            </div>
          </fieldset>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button primary sign-in" type="submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>
    </main>
  )
}
