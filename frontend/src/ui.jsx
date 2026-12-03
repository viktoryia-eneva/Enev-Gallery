// Small shared pieces: the language switch, a confirm dialog and a status line.
import { useEffect, useRef } from 'react'
import { getLang, setLang, t } from './i18n.js'

export function LangSwitch({ className = '' }) {
  const lang = getLang()
  return (
    <div className={`lang ${className}`} role="group" aria-label={t('language')}>
      <button type="button" aria-pressed={lang === 'bg'} onClick={() => setLang('bg')}>БГ</button>
      <button type="button" aria-pressed={lang === 'en'} onClick={() => setLang('en')}>EN</button>
    </div>
  )
}

// A native modal dialog: Esc, the back gesture and focus return come free
export function Confirm({ open, title, text, action, danger, onAnswer }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      className="confirm"
      aria-labelledby="confirm-title"
      onClose={() => onAnswer(ref.current.returnValue === 'yes')}
      onClick={(event) => { if (event.target === ref.current) ref.current.close('no') }}
    >
      <form method="dialog">
        <h1 id="confirm-title">{title}</h1>
        <p>{text}</p>
        <div className="confirm-actions">
          <button value="no" className="btn ghost" autoFocus>{t('cancel')}</button>
          <button value="yes" className={danger ? 'btn danger' : 'btn teal'}>{action}</button>
        </div>
      </form>
    </dialog>
  )
}

// A message that screen readers announce and that stays on screen
export function Status({ message, tone = 'info' }) {
  return (
    <p className={`status ${tone}`} role="status">
      {message}
    </p>
  )
}
