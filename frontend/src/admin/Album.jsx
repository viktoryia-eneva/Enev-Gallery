import { useEffect, useRef, useState } from 'react'
import { admin, albumLink, errorText, media, PUBLIC_URL } from '../api.js'
import { back } from '../nav.js'
import { countryName, placeName, t, tripDates, videoLength } from '../i18n.js'
import { Confirm, LangSwitch, Status } from '../ui.jsx'
import { isVideo, uploadAll } from './uploads.js'

function PlaceLine({ album, onSaved }) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  if (album.place) {
    const where = [placeName(album.place), countryName(album.place)].filter(Boolean).join(', ')
    return <p className="place-line">{t('placeSet', { place: where })}</p>
  }

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await admin.setPlace(album.trip_id, text)
      onSaved()
    } catch (problem) {
      setError(problem.status === 422 ? t('errPlaceNotFound') : errorText(problem, t))
    }
    setBusy(false)
  }

  return (
    <form className="where" onSubmit={save}>
      <h2>{t('whereIsIt')}</h2>
      <p>{t('whereHint')}</p>
      <div className="where-row">
        <input aria-label={t('place')} value={text} onChange={(e) => setText(e.target.value)}
               minLength={2} maxLength={200} required />
        <button className="btn gold" disabled={busy}>{t('savePlace')}</button>
      </div>
      {error && <p className="status error" role="alert">{error}</p>}
    </form>
  )
}

function Manage({ album, setAlbum, reload, onPublished }) {
  const [upload, setUpload] = useState(null) // { done, total, failed }
  const [message, setMessage] = useState(null)
  const [removing, setRemoving] = useState(null)
  const [publishing, setPublishing] = useState(false)
  const failedFiles = useRef([])

  async function send(files) {
    if (!files.length) return
    setMessage(null)
    setUpload({ done: 0, total: files.length, failed: 0 })
    const failed = await uploadAll(album.trip_id, files, {
      onEach: (item, kind) => setAlbum((current) => (kind === 'videos'
        ? { ...current, videos: [...current.videos, item] }
        : { ...current, photos: [...current.photos, item], cover_photo_id: current.cover_photo_id || item.id })),
      onProgress: (done, total) => setUpload((current) => ({ ...current, done, total })),
    })
    failedFiles.current = failed.map((f) => f.file)
    setUpload({ done: files.length, total: files.length, failed: failed.length })
    const refused = failed.find((f) => f.error.status === 422 || f.error.status === 413)
    if (refused) {
      const video = isVideo(refused.file)
      const key = refused.error.status === 413 ? 'errVideoTooBig' : video ? 'errNotVideo' : 'errNotPhoto'
      setMessage({ tone: 'error', text: t(key, { name: refused.file.name }) })
    }
  }

  async function makeCover(photoId) {
    setAlbum((current) => ({ ...current, cover_photo_id: photoId }))
    try {
      await admin.setCover(album.trip_id, photoId)
    } catch (problem) {
      setMessage({ tone: 'error', text: errorText(problem, t) })
      reload()
    }
  }

  async function remove(yes) {
    const { item, kind } = removing
    setRemoving(null)
    if (!yes) return
    try {
      await (kind === 'videos' ? admin.removeVideo(item.id) : admin.remove(item.id))
      setMessage({ tone: 'info', text: t('removed') })
      reload()
    } catch (problem) {
      setMessage({ tone: 'error', text: errorText(problem, t) })
    }
  }

  async function publish() {
    if (!album.photos.length && !album.videos.length) return setMessage({ tone: 'error', text: t('needPhotos') })
    if (!album.place) return setMessage({ tone: 'error', text: t('needPlace') })
    setPublishing(true)
    try {
      await admin.publish(album.trip_id)
      onPublished()
    } catch (problem) {
      setMessage({ tone: 'error', text: errorText(problem, t) })
      setPublishing(false)
    }
  }

  const where = placeName(album.place)
  const busy = upload && upload.done < upload.total

  return (
    <>
      <label className={`drop ${busy ? 'busy' : ''}`}>
        <input className="sr-only" type="file" accept="image/*,video/*" multiple disabled={busy}
               onChange={(e) => { send([...e.target.files]); e.target.value = '' }} />
        <span className="drop-icon" aria-hidden="true">＋</span>
        <span className="drop-title">{album.photos.length ? t('addMore') : t('addPhotos')}</span>
        <span className="drop-hint">{t('addPhotosHint')}</span>
      </label>

      {upload && (
        <div className="upload">
          <div className="upload-line">
            <span>{busy ? t('uploading', { done: Math.floor(upload.done), total: upload.total })
                        : t('uploadedAll', { n: upload.total - upload.failed })}</span>
          </div>
          <progress max={upload.total} value={upload.done} aria-label={t('addPhotos')} />
          {!busy && upload.failed > 0 && (
            <p className="status error" role="status">
              {t('failedSome', { n: upload.failed })}{' '}
              <button type="button" className="link" onClick={() => send(failedFiles.current)}>{t('retry')}</button>
            </p>
          )}
        </div>
      )}

      <div className="auto">
        <p className="auto-title">{t('autoTitle')}</p>
        <ul>
          <li><span aria-hidden="true">✓</span>{t('autoLogo')}</li>
          <li><span aria-hidden="true">✓</span>{t('autoSize')}</li>
          <li><span aria-hidden="true">✓</span>{t('autoGps')}</li>
          <li><span aria-hidden="true">✓</span>{t('autoVideo')}</li>
          {where && <li><span aria-hidden="true">✓</span>{t('autoPlace', { place: where })}</li>}
        </ul>
      </div>

      {message && <Status message={message.text} tone={message.tone} />}

      {album.videos.length > 0 && (
        <>
          <h2 className="section">{t('videos', { n: album.videos.length })}</h2>
          <ul className="thumbs clips">
            {album.videos.map((video) => (
              <li key={video.id}>
                <img src={media(video.poster_url)} alt="" loading="lazy" width={video.width} height={video.height} />
                <span className="clip-len">▶ {videoLength(video.seconds)}</span>
                <button type="button" className="x" aria-label={t('removeVideo')}
                        onClick={() => setRemoving({ item: video, kind: 'videos' })}>✕</button>
              </li>
            ))}
          </ul>
        </>
      )}

      <h2 className="section">{t('pickCover')}</h2>
      {album.photos.length === 0 && <p className="muted pad">{t('noPhotosYet')}</p>}
      <ul className="thumbs">
        {album.photos.map((photo) => {
          const isCover = photo.id === album.cover_photo_id
          return (
            <li key={photo.id} className={isCover ? 'is-cover' : ''}>
              <img src={media(photo.thumb_url)} alt="" loading="lazy" width={photo.width} height={photo.height} />
              <button type="button" className="star" aria-pressed={isCover}
                      aria-label={isCover ? t('cover') : t('makeCover')} onClick={() => makeCover(photo.id)}>
                {isCover ? `★ ${t('cover')}` : '☆'}
              </button>
              <button type="button" className="x" aria-label={t('removePhoto')}
                      onClick={() => setRemoving({ item: photo, kind: 'photos' })}>✕</button>
            </li>
          )
        })}
      </ul>

      <div className="sticky">
        <button type="button" className="btn teal big" onClick={publish} disabled={publishing || busy}>
          {publishing ? t('publishing') : t('publish')}
        </button>
      </div>

      <Confirm open={Boolean(removing)}
               title={t(removing?.kind === 'videos' ? 'removeVideoQuestion' : 'removeQuestion')}
               text={t('removeText')} action={t('remove')} danger onAnswer={remove} />
    </>
  )
}

function legacyCopy(text) {
  const previousFocus = document.activeElement
  const field = Object.assign(document.createElement('textarea'), { value: text })
  field.setAttribute('readonly', '')
  field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0'
  document.body.append(field)
  field.select()
  try {
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    field.remove()
    previousFocus?.focus({ preventScroll: true })
  }
}

function Published({ album, onManage, onHidden }) {
  const [copy, setCopy] = useState(null)
  const [hiding, setHiding] = useState(false)
  const link = albumLink(album.slug)
  const coverPhoto = album.photos.find((photo) => photo.id === album.cover_photo_id) || album.photos[0]
  // A trip with only a video shows the video's still
  const cover = coverPhoto || (album.videos[0] && { thumb_url: album.videos[0].poster_url })

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link)
      setCopy({ tone: 'ok', text: t('copied') })
    } catch {
      // Some in-app browsers refuse the clipboard; the old way still works there
      setCopy(legacyCopy(link) ? { tone: 'ok', text: t('copied') } : { tone: 'error', text: t('copyFailed') })
    }
  }

  async function hide(yes) {
    setHiding(false)
    if (!yes) return
    await admin.unpublish(album.trip_id)
    onHidden()
  }

  return (
    <>
      <p className="okbox"><span aria-hidden="true">📍</span>{t('publishedBox')}</p>

      <h2 className="section">{t('fbPreview')}</h2>
      <figure className="fb">
        {cover && <img src={media(cover.thumb_url)} alt="" />}
        <figcaption>
          <span className="fb-host">{new URL(PUBLIC_URL).host}</span>
          <span className="fb-title">{album.destination} · {t('brandName')}</span>
        </figcaption>
      </figure>
      <p className="link-text">{link}</p>

      <h2 className="section">{t('soFar')}</h2>
      <dl className="stats">
        <div><dt>{t('views')}</dt><dd>{album.stats.views}</dd></div>
        <div><dt>{t('downloads')}</dt><dd>{album.stats.downloads}</dd></div>
        <div><dt>{t('shares')}</dt><dd>{album.stats.shares}</dd></div>
      </dl>

      <div className="row-actions">
        <button type="button" className="btn ghost" onClick={onManage}>{t('managePhotos')}</button>
        <button type="button" className="btn ghost" onClick={() => setHiding(true)}>{t('hideFromMap')}</button>
      </div>

      <div className="sticky">
        {copy && <Status message={copy.text} tone={copy.tone} />}
        <button type="button" className="btn gold big" onClick={copyLink}>⧉ {t('copyLink')}</button>
      </div>

      <Confirm open={hiding} title={t('hideQuestion')} text={t('hideText')} action={t('hide')} onAnswer={hide} />
    </>
  )
}

export default function Album({ tripId }) {
  const [album, setAlbum] = useState(null)
  const [view, setView] = useState(null) // 'manage' | 'published'
  const [error, setError] = useState('')

  const reload = () => admin.album(tripId).then(setAlbum).catch((problem) => setError(errorText(problem, t)))

  useEffect(() => {
    // Opening the screen starts the album (and finds the place) if needed
    admin.open(tripId).then((data) => {
      setAlbum(data)
      setView(data.status === 'published' ? 'published' : 'manage')
    }).catch((problem) => setError(errorText(problem, t)))
  }, [tripId])

  return (
    <section className="screen album">
      <header className="band">
        <div className="band-row">
          <button type="button" className="band-back" onClick={() => back('/admin')}>← {t('allTrips')}</button>
          <LangSwitch className="on-teal" />
        </div>
        <h1>{album ? album.destination : '…'}</h1>
        {album && (
          <p className="band-lede">
            {tripDates(album.departure_date, album.return_date)}
            {album.photos.length > 0 && ` · ${t('photos', { n: album.photos.length })}`}
            {album.videos.length > 0 && ` · ${t('videos', { n: album.videos.length })}`}
          </p>
        )}
        {album && <PlaceLine album={album} onSaved={reload} />}
      </header>

      {error && <Status message={error} tone="error" />}
      {!album && !error && <p className="muted pad">{t('loading')}</p>}

      {album && view === 'manage' && (
        <Manage album={album} setAlbum={setAlbum} reload={reload}
                onPublished={() => reload().then(() => setView('published'))} />
      )}
      {album && view === 'published' && (
        <Published album={album} onManage={() => setView('manage')}
                   onHidden={() => reload().then(() => setView('manage'))} />
      )}
    </section>
  )
}
