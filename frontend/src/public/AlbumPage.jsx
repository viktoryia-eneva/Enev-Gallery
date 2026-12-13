// The page a Facebook post links to: the trip's album on top, the map of
// every trip below it, and where the next trips are.
import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { FACEBOOK_URL, SITE_URL, gallery, media } from '../api.js'
import { go } from '../nav.js'
import { countryName, t, tripDates, tripName, videoLength } from '../i18n.js'
import { LangSwitch } from '../ui.jsx'

// The map library is big: it loads only on pages that show the map
const GalleryMap = lazy(() => import('./GalleryMap.jsx'))
import Lightbox from './Lightbox.jsx'
import { shareAlbum } from './share.js'

export default function AlbumPage({ slug }) {
  const [album, setAlbum] = useState(null)
  const [albums, setAlbums] = useState(null)
  const [missing, setMissing] = useState(false)
  const [order, setOrder] = useState('order')
  const [open, setOpen] = useState(null)

  useEffect(() => {
    if (!slug) {
      setMissing(true)
      return
    }
    gallery.album(slug).then((data) => {
      setAlbum(data)
      document.title = `${tripName(data)} · ${t('brandName')}`
      // One view per visit, not per reload
      const seen = `gallery_seen_${slug}`
      if (!sessionStorage.getItem(seen)) {
        sessionStorage.setItem(seen, '1')
        gallery.count(slug, 'view')
      }
    }).catch(() => setMissing(true))
    gallery.albums().then(setAlbums).catch(() => setAlbums([]))
  }, [slug])

  const photos = useMemo(() => {
    if (!album) return []
    const list = album.photos.map((photo, position) => ({ ...photo, position }))
    return order === 'top' ? [...list].sort((a, b) => b.download_count - a.download_count) : list
  }, [album, order])

  if (missing) {
    return (
      <section className="soon">
        <img src="/logo-192.png" alt="" width="96" height="96" />
        <p>{t('notFound')}</p>
        <button type="button" className="btn teal" onClick={() => go('/')}>{t('toMap')}</button>
      </section>
    )
  }
  if (!album) return <p className="muted pad">{t('loading')}</p>

  const cover = album.cover || album.photos[0]

  return (
    <article className="album-page">
      <nav className="album-nav">
        <a href="/" className="album-brand" onClick={(e) => { e.preventDefault(); go('/', 'backward') }}>
          <img src="/logo-192.png" alt="" width="48" height="48" />
          <span>
            <strong>{t('brandName')}</strong>
            <small>{t('company')}</small>
          </span>
        </a>
        <button type="button" className="chip" onClick={() => go('/', 'backward')}>{t('toMap')}</button>
        <LangSwitch className="chip-lang" />
      </nav>

      <header className="hero">
        {cover && (
          <img className="hero-img" src={media(cover.url)}
               srcSet={`${media(cover.thumb_url)} 800w, ${media(cover.url)} 2560w`} sizes="100vw"
               alt="" fetchPriority="high" />
        )}
        <div className="hero-info">
          <div>
            <p className="eyebrow">{countryName(album.place)} · {tripDates(album.departure_date, album.return_date)}</p>
            <h1>{tripName(album)}</h1>
            <p className="hero-sub">
              {[album.subtitle?.bg,
                album.photos.length > 0 && t('photos', { n: album.photos.length }),
                album.videos.length > 0 && t('videos', { n: album.videos.length })].filter(Boolean).join(' · ')}
            </p>
            <p className="hero-note hand">{t('findYourself')}</p>
          </div>
          <div className="hero-actions">
            {album.photos.length > 0 && (
              <a className="btn gold" href={gallery.zipUrl(slug)} download>⬇ {t('downloadAll')}</a>
            )}
            <button type="button" className="btn fb" onClick={() => shareAlbum(album)}>f {t('share')}</button>
          </div>
        </div>
      </header>

      {album.videos.length > 0 && (
        <section className="clips-band" aria-labelledby="clips-title">
          <h2 id="clips-title">{t('watchVideo')}</h2>
          <div className="clips-row">
            {album.videos.map((video) => (
              <figure key={video.id} className="clip"
                      style={{ '--ratio': `${video.width} / ${video.height}` }}>
                {/* preload="none": nothing is downloaded until play is pressed */}
                <video controls playsInline preload="none" poster={media(video.poster_url)}
                       width={video.width} height={video.height}>
                  <source src={media(video.url)} type="video/mp4" />
                </video>
                <figcaption>
                  <span className="clip-time">▶ {videoLength(video.seconds)}</span>
                  <a className="btn line small" href={gallery.videoDownloadUrl(video.id)} download>
                    ⬇ {t('downloadVideo')}
                  </a>
                </figcaption>
              </figure>
            ))}
          </div>
        </section>
      )}

      {album.photos.length > 0 && <section className="wall" aria-labelledby="wall-title">
        <div className="wall-head">
          <h2 id="wall-title">{t('allPhotos')}</h2>
          <p>{t('tapPhoto')}</p>
          <div className="sort" role="group">
            <button type="button" aria-pressed={order === 'order'} onClick={() => setOrder('order')}>{t('byOrder')}</button>
            <button type="button" aria-pressed={order === 'top'} onClick={() => setOrder('top')}>{t('mostDownloaded')}</button>
          </div>
        </div>
        <ul className="photo-wall">
          {photos.map((photo) => (
            <li key={photo.id}>
              <button type="button" onClick={() => setOpen(photo.position)}
                      aria-label={`${tripName(album)} ${photo.position + 1}`}>
                <img src={media(photo.thumb_url)} alt="" loading="lazy" decoding="async"
                     width={photo.width} height={photo.height} />
                {photo.download_count > 0 && <span className="dl">⬇ {photo.download_count}</span>}
              </button>
            </li>
          ))}
        </ul>
      </section>}

      <section className="more" aria-labelledby="more-title">
        <h2 id="more-title">{t('moreMemories')}</h2>
        <p>{t('moreHint')}</p>
        {albums && (
          <Suspense fallback={<div className="map-wait" />}><GalleryMap albums={albums} embedded
                      onOpenAlbum={(other) => go(other === slug ? `/${slug}` : `/?trip=${other}`)} /></Suspense>
        )}
      </section>

      <section className="cta">
        <img src="/logo-192.png" alt="" width="80" height="80" loading="lazy" />
        <div>
          <h2>{t('nextTrips')}</h2>
          <p>{t('nextHint')}</p>
        </div>
        <div className="cta-actions">
          <a className="btn gold" href={SITE_URL} target="_blank" rel="noopener">enevgroup.com</a>
          <a className="btn fb" href={FACEBOOK_URL} target="_blank" rel="noopener">f Facebook</a>
        </div>
      </section>
      <footer className="foot">© Enev Group Holiday · {t('footer')} · {t('mapAttribution')} © OpenStreetMap</footer>

      {/* Always in reach: the map of every trip is the heart of the gallery */}
      <a href="/" className="map-fab" onClick={(e) => { e.preventDefault(); go('/', 'backward') }}>
        <span aria-hidden="true" className="map-fab-icon">🗺</span>
        <span className="map-fab-text"><strong>{t('mapButton')}</strong> <small>{t('mapButtonSub')}</small></span>
      </a>

      <Lightbox album={album} index={open} onIndex={setOpen} onClose={() => setOpen(null)} />
    </article>
  )
}
