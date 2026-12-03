import { lazy, Suspense, useEffect, useState } from 'react'
import { gallery } from '../api.js'
import { go } from '../nav.js'
import { t } from '../i18n.js'
import { LangSwitch } from '../ui.jsx'

// The map library is big: it loads only on pages that show the map
const GalleryMap = lazy(() => import('./GalleryMap.jsx'))

export default function Home() {
  const [albums, setAlbums] = useState(null)
  const arriveSlug = new URLSearchParams(location.search).get('trip')

  useEffect(() => {
    document.title = `${t('brandName')} · ${t('company')}`
    gallery.albums().then(setAlbums).catch(() => setAlbums([]))
  }, [])

  const years = [...new Set((albums || []).map((a) => String(a.departure_date).slice(0, 4)))].sort()

  return (
    <section className="home">
      {albums && (
        <Suspense fallback={null}><GalleryMap albums={albums} arriveSlug={arriveSlug} onOpenAlbum={(slug) => go(`/${slug}`)} /></Suspense>
      )}
      <header className="home-brand glass">
        <img src="/logo-192.png" alt="" width="56" height="56" />
        <div>
          <h1>{t('brandName')}</h1>
          <p>{t('company')}{years.length === 1 && ` · ${t('tripsThisYear', { year: years[0] })}`}</p>
        </div>
      </header>
      <LangSwitch className="glass home-lang" />
      {albums && albums.length > 0 && <p className="home-hint hand">{t('pickPhoto')}</p>}
    </section>
  )
}
