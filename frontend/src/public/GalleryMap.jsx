// The map of all published trips. Every town is a polaroid with the trip's
// cover; towns too close to each other on screen stack into one polaroid
// that zooms in when tapped. Tapping a town flies the camera down over it
// (satellite) with its photos floating above.
import { useEffect, useMemo, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { gallery, media } from '../api.js'
import { countryName, getLang, placeName, t, tripDates } from '../i18n.js'
import { HOME_BOUNDS, SOFIA, STYLE_URL, recolour, showSatellite } from './mapStyle.js'
import { shareAlbum } from './share.js'

// The map's own help texts and buttons, in the page's language
const MAP_TEXTS = {
  bg: {
    'CooperativeGesturesHandler.WindowsHelpText': 'Използвай Ctrl + колелцето, за да приближиш картата',
    'CooperativeGesturesHandler.MacHelpText': 'Използвай ⌘ + колелцето, за да приближиш картата',
    'CooperativeGesturesHandler.MobileHelpText': 'Използвай два пръста, за да местиш картата',
    'NavigationControl.ZoomIn': 'Приближи', 'NavigationControl.ZoomOut': 'Отдалечи',
    'AttributionControl.ToggleAttribution': 'Покажи източниците на картата',
  },
  en: {},
}

const reduceMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches
const isPhone = () => innerWidth < 640
// Room for the title on top and the buttons below; polaroids rise above their town
const homePadding = () => (isPhone() ? { top: 120, bottom: 70, left: 30, right: 44 } : { top: 130, bottom: 60, left: 60, right: 60 })

// One polaroid per town; several trips to the same town share it
function groupByPlace(albums) {
  const groups = new Map()
  for (const album of albums) {
    if (!album.place) continue
    const key = `${album.place.lat.toFixed(3)},${album.place.lng.toFixed(3)}`
    if (!groups.has(key)) groups.set(key, { key, place: album.place, albums: [], photos: 0, videos: 0 })
    const group = groups.get(key)
    group.albums.push(album)
    group.photos += album.photo_count
    group.videos += album.video_count || 0
  }
  return [...groups.values()]
}

const inHome = ({ lng, lat }) =>
  lng >= HOME_BOUNDS[0][0] && lng <= HOME_BOUNDS[1][0] && lat >= HOME_BOUNDS[0][1] && lat <= HOME_BOUNDS[1][1]

// A small, steady tilt per town so the polaroids look hand-pinned
const tilt = (key) => ([...key].reduce((a, c) => a + c.charCodeAt(0), 0) % 13) - 6

function polaroid({ img, caption, count, label, stack, className = '' }) {
  const el = document.createElement('div')
  el.className = 'pin-wrap'
  const button = document.createElement('button')
  button.type = 'button'
  button.className = `pol ${stack ? 'stack' : ''} ${className}`
  button.setAttribute('aria-label', label)
  button.style.setProperty('--tilt', `${tilt(caption)}deg`)
  const image = document.createElement('img')
  image.alt = ''
  image.decoding = 'async'
  if (img) image.src = img
  const cap = document.createElement('span')
  cap.className = 'pol-cap'
  cap.textContent = caption
  button.append(image, cap)
  if (count) {
    const badge = document.createElement('span')
    badge.className = 'pol-n'
    badge.textContent = count
    button.append(badge)
  }
  el.append(button)
  return { el, button }
}

export default function GalleryMap({ albums, embedded = false, arriveSlug, onOpenAlbum }) {
  const box = useRef(null)
  const mapRef = useRef(null)
  const pins = useRef([])
  const floating = useRef([])
  const [ready, setReady] = useState(false)
  const [far, setFar] = useState(false)
  const [arrival, setArrival] = useState(null) // { group, album }
  const groups = useMemo(() => groupByPlace(albums), [albums])
  const farGroups = groups.filter((group) => !inHome(group.place))

  // ---- the map itself --------------------------------------------------------
  useEffect(() => {
    const map = new maplibregl.Map({
      container: box.current,
      style: STYLE_URL,
      bounds: HOME_BOUNDS,
      fitBoundsOptions: { padding: homePadding() },
      attributionControl: { compact: true },
      cooperativeGestures: embedded,
      locale: MAP_TEXTS[getLang()],
      maxPitch: 70,
      dragRotate: false,
    })
    map.touchZoomRotate.disableRotation()
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right')
    map.on('style.load', () => {
      recolour(map, getLang())
      setReady(true)
    })
    mapRef.current = map

    const home = document.createElement('div')
    home.className = 'home-pin'
    home.innerHTML = `<span class="home-dot"></span><span class="home-label hand"><span></span><span class="home-more"></span></span>`
    const [town, ...rest] = t('sofiaStart').split(' · ')
    home.querySelector('.home-label span').textContent = town
    home.querySelector('.home-more').textContent = rest.length ? ` · ${rest.join(' · ')}` : ''
    new maplibregl.Marker({ element: home, anchor: 'left', offset: [-9, 0] }).setLngLat(SOFIA).addTo(map)

    return () => map.remove()
  }, [embedded])

  // ---- polaroids, stacked when they would cover each other -------------------
  useEffect(() => {
    const map = mapRef.current
    if (!ready || !map) return undefined

    function draw() {
      for (const pin of pins.current) pin.remove()
      pins.current = []
      if (arrival) return

      // A polaroid sits above its town; two overlap when their boxes would
      const [width, height] = isPhone() ? [70, 74] : [104, 100]
      const clusters = []
      const sorted = [...groups].sort((a, b) => b.photos - a.photos)
      for (const group of sorted) {
        const point = map.project([group.place.lng, group.place.lat])
        const near = clusters.find((c) => Math.abs(c.point.x - point.x) < width && Math.abs(c.point.y - point.y) < height)
        if (near) near.members.push(group)
        else clusters.push({ point, members: [group], lead: group })
      }

      for (const cluster of clusters) {
        const { lead, members } = cluster
        const album = lead.albums[0]
        const stack = members.length > 1
        const photos = members.reduce((n, g) => n + g.photos, 0)
        const videos = members.reduce((n, g) => n + g.videos, 0)
        const { el, button } = polaroid({
          img: album.cover ? media(album.cover.thumb_url) : '',
          caption: stack ? `${placeName(lead.place)} +${members.length - 1}` : placeName(lead.place),
          // "12 ▶" when there is a video too
          count: videos ? (photos ? `${photos} ▶` : '▶') : photos,
          stack,
          label: stack
            ? `${members.map((g) => placeName(g.place)).join(', ')} · ${t('zoomCloser')}`
            : [placeName(lead.place), photos && t('photos', { n: photos }), videos && t('videos', { n: videos })]
              .filter(Boolean).join(' · '),
        })
        button.addEventListener('click', () => {
          if (stack) {
            const bounds = new maplibregl.LngLatBounds()
            for (const g of members) bounds.extend([g.place.lng, g.place.lat])
            map.fitBounds(bounds, { padding: isPhone() ? 90 : 160, maxZoom: 11, duration: reduceMotion() ? 0 : 1200 })
          } else if (embedded) {
            onOpenAlbum(album.slug, { arrive: true })
          } else {
            arrive(lead)
          }
        })
        pins.current.push(
          new maplibregl.Marker({ element: el, anchor: 'bottom' })
            .setLngLat([lead.place.lng, lead.place.lat]).addTo(map),
        )
      }
    }

    draw()
    map.on('moveend', draw)
    return () => map.off('moveend', draw)
  }, [ready, groups, arrival, embedded]) // eslint-disable-line react-hooks/exhaustive-deps

  // ---- arriving over a town ----------------------------------------------------
  function arrive(group, album = group.albums[0]) {
    const map = mapRef.current
    setArrival({ group, album })
    showSatellite(map, true)
    const camera = {
      center: [group.place.lng, group.place.lat],
      zoom: 14,
      pitch: 55,
      bearing: 18,
      // The town sits low on the screen so its photos can float above it
      padding: isPhone() ? { top: 300, bottom: 260, left: 0, right: 0 } : { top: 380, bottom: 40, left: 0, right: 0 },
    }
    if (reduceMotion()) map.jumpTo(camera)
    else map.flyTo({ ...camera, duration: 3200, essential: true })
    floatPhotos(group, album)
  }

  async function floatPhotos(group, album) {
    for (const marker of floating.current) marker.remove()
    floating.current = []
    let photos = []
    try {
      const data = await gallery.album(album.slug)
      // A trip with only a video floats the video's still
      photos = (data.photos.length ? data.photos : data.videos.map((v) => ({ thumb_url: v.poster_url }))).slice(0, 6)
    } catch {
      return
    }
    const map = mapRef.current
    const scale = isPhone() ? 0.5 : 1
    // From the middle outwards, so a few photos still sit above the town
    const spots = [[0, -225], [-135, -205], [135, -200], [-270, -150], [265, -145], [0, -60]]
    photos.forEach((photo, index) => {
      const [x, y] = spots[index]
      const { el, button } = polaroid({
        img: media(photo.thumb_url), caption: '', label: t('viewPhotos'), className: 'big',
      })
      el.style.setProperty('--delay', `${0.9 + index * 0.18}s`)
      el.classList.add('floating')
      button.addEventListener('click', () => onOpenAlbum(album.slug))
      floating.current.push(
        new maplibregl.Marker({ element: el, anchor: 'bottom', offset: [x * scale, y * scale] })
          .setLngLat([group.place.lng, group.place.lat]).addTo(map),
      )
    })
  }

  function leave() {
    const map = mapRef.current
    for (const marker of floating.current) marker.remove()
    floating.current = []
    showSatellite(map, false)
    setArrival(null)
    const camera = { pitch: 0, bearing: 0, padding: homePadding() }
    map.fitBounds(far ? allBounds() : HOME_BOUNDS, { ...camera, duration: reduceMotion() ? 0 : 2200 })
  }

  function allBounds() {
    const bounds = new maplibregl.LngLatBounds(HOME_BOUNDS[0], HOME_BOUNDS[1])
    for (const group of groups) bounds.extend([group.place.lng, group.place.lat])
    return bounds
  }

  function toggleFar() {
    const map = mapRef.current
    map.fitBounds(far ? HOME_BOUNDS : allBounds(), { padding: homePadding(), duration: reduceMotion() ? 0 : 1800 })
    setFar(!far)
  }

  // A link like /?trip=krayova-2026-11-14 lands straight over that town
  useEffect(() => {
    if (!ready || !arriveSlug) return
    const group = groups.find((g) => g.albums.some((a) => a.slug === arriveSlug))
    if (group) arrive(group, group.albums.find((a) => a.slug === arriveSlug))
  }, [ready, arriveSlug, groups]) // eslint-disable-line react-hooks/exhaustive-deps

  const { album } = arrival || {}

  return (
    <div className={`gallery-map ${embedded ? 'embedded' : 'full'} ${arrival ? 'arrived' : ''}`}>
      <div ref={box} className="map-box" aria-label={t('moreHint')} role="region" />

      {!arrival && farGroups.length > 0 && (
        <button type="button" className="glass pill far" onClick={toggleFar}>
          {far ? t('backHome') : t('farther', { names: farGroups.map((g) => placeName(g.place)).join(' · ') })}
        </button>
      )}

      {!embedded && !arrival && groups.length > 0 && (
        <label className="glass pill search">
          <span aria-hidden="true">⌕</span>
          <input list="towns" placeholder={t('searchCity')} aria-label={t('searchLabel')}
                 onChange={(event) => {
                   const group = groups.find((g) => placeName(g.place) === event.target.value)
                   if (group) { event.target.value = ''; event.target.blur(); arrive(group) }
                 }} />
          <datalist id="towns">
            {groups.map((g) => <option key={g.key} value={placeName(g.place)} />)}
          </datalist>
        </label>
      )}

      {groups.length === 0 && <p className="map-empty hand">{t('emptyMap')}</p>}

      {arrival && (
        <>
          <button type="button" className="glass pill back-all" onClick={leave}>{t('allJourneys')}</button>
          <section className="arrival glass" aria-live="polite">
            <p className="eyebrow">{countryName(arrival.group.place)} · {tripDates(album.departure_date, album.return_date)}</p>
            <h2>{placeName(arrival.group.place)}</h2>
            <p className="arrival-sub">
              {album.destination !== placeName(arrival.group.place) && `${album.destination} · `}
              {[album.photo_count > 0 && t('photos', { n: album.photo_count }),
                album.video_count > 0 && t('videos', { n: album.video_count })].filter(Boolean).join(' · ')}
            </p>
            {arrival.group.albums.length > 1 && (
              <div className="arrival-trips">
                {arrival.group.albums.map((a) => (
                  <button key={a.slug} type="button" aria-pressed={a.slug === album.slug}
                          onClick={() => { setArrival({ ...arrival, album: a }); floatPhotos(arrival.group, a) }}>
                    {tripDates(a.departure_date, a.return_date)}
                  </button>
                ))}
              </div>
            )}
            <div className="arrival-actions">
              <button type="button" className="btn gold" onClick={() => onOpenAlbum(album.slug)}>
                {album.photo_count > 0 ? t('viewPhotos') : t('watchVideoButton')}
              </button>
              {album.photo_count > 0 && (
                <a className="btn line" href={gallery.zipUrl(album.slug)} download>⬇ {t('downloadAll')}</a>
              )}
              <button type="button" className="btn fb" aria-label={t('share')} onClick={() => shareAlbum(album)}>f</button>
            </div>
          </section>
        </>
      )}
    </div>
  )
}
