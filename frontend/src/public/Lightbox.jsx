// One photo on the whole screen: arrows, keys or a swipe for the next one,
// and the download button. A native <dialog>: Esc and the back gesture close it.
import { useEffect, useRef } from 'react'
import { gallery, media } from '../api.js'
import { t, tripName } from '../i18n.js'

export default function Lightbox({ album, index, onIndex, onClose }) {
  const ref = useRef(null)
  const swipe = useRef(null)
  const photos = album.photos
  const photo = index === null ? null : photos[index]

  useEffect(() => {
    const dialog = ref.current
    if (photo && !dialog.open) dialog.showModal()
    if (!photo && dialog.open) dialog.close()
  }, [photo])

  const step = (by) => onIndex((index + by + photos.length) % photos.length)

  // The next photo is fetched early so the swipe feels instant
  useEffect(() => {
    if (!photo) return
    const next = photos[(index + 1) % photos.length]
    const image = new Image()
    image.src = media(next.url)
  }, [photo]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <dialog
      ref={ref}
      className="lightbox"
      aria-label={tripName(album)}
      onClose={onClose}
      onKeyDown={(event) => {
        if (event.key === 'ArrowRight') step(1)
        if (event.key === 'ArrowLeft') step(-1)
      }}
      onPointerDown={(event) => { swipe.current = event.pointerType === 'mouse' ? null : event.clientX }}
      onPointerUp={(event) => {
        if (swipe.current === null) return
        const dx = event.clientX - swipe.current
        swipe.current = null
        if (Math.abs(dx) > 50) step(dx < 0 ? 1 : -1)
      }}
      onClick={(event) => { if (event.target === ref.current || event.target.classList.contains('lb-stage')) ref.current.close() }}
    >
      {photo && (
        <>
          <div className="lb-top">
            <img src="/favicon.png" alt="" width="36" height="36" />
            <span>{tripName(album)}</span>
            <span className="lb-count">{t('photoOf', { i: index + 1, n: photos.length })}</span>
            <form method="dialog"><button className="lb-x" aria-label={t('close')}>✕</button></form>
          </div>
          <div className="lb-stage">
            <img key={photo.id} src={media(photo.url)} alt={`${tripName(album)} ${index + 1}`}
                 width={photo.width} height={photo.height} />
            {photos.length > 1 && (
              <>
                <button type="button" className="lb-arrow left" aria-label={t('prev')} onClick={() => step(-1)}>‹</button>
                <button type="button" className="lb-arrow right" aria-label={t('next')} onClick={() => step(1)}>›</button>
              </>
            )}
          </div>
          <div className="lb-actions">
            <a className="btn gold" href={gallery.downloadUrl(photo.id)} download>⬇ {t('downloadPhoto')}</a>
          </div>
          <p className="lb-swipe hand">{t('swipeHint')}</p>
        </>
      )}
    </dialog>
  )
}
