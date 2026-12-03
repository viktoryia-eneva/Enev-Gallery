import { useState } from 'react'
import { errorText, login } from '../api.js'
import { t } from '../i18n.js'
import { LangSwitch } from '../ui.jsx'

export default function Login({ onDone }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(email, password)
      onDone()
    } catch (problem) {
      setError(problem.status === 401 ? t('errLogin') : errorText(problem, t))
      setBusy(false)
    }
  }

  return (
    <section className="screen login">
      <LangSwitch className="login-lang" />
      <img className="login-logo" src="/logo-192.png" alt="Enev Group Holiday" width="112" height="112" />
      <p className="eyebrow">{t('brandName')} · {t('adminTitle')}</p>
      <h1>{t('welcome')}</h1>
      <p className="lede">{t('loginLede')}</p>

      <form onSubmit={submit} className="login-form">
        <label className="field">
          <span>{t('email')}</span>
          <input type="email" autoComplete="username" required value={email}
                 onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">
          <span>{t('password')}</span>
          <span className="password">
            <input type={show ? 'text' : 'password'} autoComplete="current-password" required
                   value={password} onChange={(e) => setPassword(e.target.value)} />
            <button type="button" className="eye" onClick={() => setShow(!show)}
                    aria-label={show ? t('hidePassword') : t('showPassword')} aria-pressed={show}>
              {show ? '◡' : '◉'}
            </button>
          </span>
        </label>
        {error && <p className="status error" role="alert">{error}</p>}
        <button className="btn gold big" disabled={busy}>{busy ? t('signingIn') : t('signIn')}</button>
      </form>
    </section>
  )
}
