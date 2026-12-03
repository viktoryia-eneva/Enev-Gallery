import { useEffect, useState } from 'react'
import { session } from './api.js'
import { usePath } from './nav.js'
import { t, useLang } from './i18n.js'
import Login from './admin/Login.jsx'
import Trips from './admin/Trips.jsx'
import Album from './admin/Album.jsx'

function AdminApp() {
  const path = usePath()
  const [loggedIn, setLoggedIn] = useState(Boolean(session.token()))

  useEffect(() => {
    const onLogout = () => setLoggedIn(false)
    window.addEventListener('gallery:logout', onLogout)
    return () => window.removeEventListener('gallery:logout', onLogout)
  }, [])

  useEffect(() => {
    document.title = `${t('adminTitle')} · ${t('brandName')}`
  }, [])

  if (!loggedIn) return <Login onDone={() => setLoggedIn(true)} />
  const trip = /^\/admin\/trip\/(\d+)$/.exec(path)
  if (trip) return <Album key={trip[1]} tripId={Number(trip[1])} />
  return <Trips />
}

// The public map and albums come in the next step
function ComingSoon() {
  return (
    <section className="soon">
      <img src="/logo-192.png" alt="" width="96" height="96" />
      <h1>{t('brandName')}</h1>
      <p className="hand">{t('soon')}</p>
    </section>
  )
}

export default function App() {
  const path = usePath()
  // A new language redraws every screen with the new texts
  const lang = useLang()
  const admin = path === '/admin' || path.startsWith('/admin/')
  return (
    <main className={admin ? 'app admin' : 'app'} key={lang}>
      {admin ? <AdminApp /> : <ComingSoon />}
    </main>
  )
}
