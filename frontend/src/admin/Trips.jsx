import { useEffect, useState } from 'react'
import { admin, errorText, logout, media } from '../api.js'
import { go } from '../nav.js'
import { t, tripDates } from '../i18n.js'
import { LangSwitch, Status } from '../ui.jsx'

function TripRow({ trip }) {
  const waiting = trip.state !== 'published'
  return (
    <li>
      <button type="button" className={`trip ${trip.state === 'empty' ? 'hot' : ''}`}
              onClick={() => go(`/admin/trip/${trip.trip_id}`)}>
        <span className="trip-thumb" aria-hidden="true">
          {trip.cover_thumb_url ? <img src={media(trip.cover_thumb_url)} alt="" /> : '+'}
        </span>
        <span className="trip-text">
          <span className="trip-name">{trip.destination}</span>
          <span className="trip-meta">
            {tripDates(trip.departure_date, trip.return_date)}
            {trip.photo_count > 0 && ` · ${t('photos', { n: trip.photo_count })}`}
          </span>
          <span className={`tag ${waiting ? 'wait' : 'ok'}`}>
            {trip.state === 'empty' ? t('stateEmpty') : trip.state === 'draft' ? t('stateDraft') : t('statePublished')}
          </span>
        </span>
        <span className="chev" aria-hidden="true">›</span>
      </button>
    </li>
  )
}

export default function Trips() {
  const [trips, setTrips] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    admin.trips().then(setTrips).catch((problem) => setError(errorText(problem, t)))
  }, [])

  const waiting = (trips || []).filter((trip) => trip.state !== 'published')
  const published = (trips || []).filter((trip) => trip.state === 'published')

  return (
    <section className="screen trips">
      <header className="band">
        <div className="band-row">
          <img src="/logo-192.png" alt="" width="44" height="44" />
          <div>
            <p className="eyebrow">{t('brandName')}</p>
            <p className="band-sub">{t('adminTitle')}</p>
          </div>
          <LangSwitch className="on-teal" />
        </div>
        <h1>{t('hello')}</h1>
        {trips && <p className="band-lede">{waiting.length ? t('waitingCount', { n: waiting.length }) : t('noneWaiting')}</p>}
      </header>

      <a href="/" className="map-card">
        <span className="map-card-icon" aria-hidden="true">🗺</span>
        <span>
          <strong>{t('seeMap')}</strong>
          <small>{t('seeMapHint')}</small>
        </span>
        <span className="chev" aria-hidden="true">›</span>
      </a>

      {error && <Status message={error} tone="error" />}
      {!trips && !error && <p className="muted pad">{t('loading')}</p>}
      {trips && trips.length === 0 && <p className="muted pad">{t('noTrips')}</p>}

      {waiting.length > 0 && (
        <>
          <h2 className="section">{t('waiting')}</h2>
          <ul className="trip-list">{waiting.map((trip) => <TripRow key={trip.trip_id} trip={trip} />)}</ul>
        </>
      )}
      {published.length > 0 && (
        <>
          <h2 className="section">{t('published')}</h2>
          <ul className="trip-list">{published.map((trip) => <TripRow key={trip.trip_id} trip={trip} />)}</ul>
        </>
      )}

      <p className="note">{t('fromManagement')}</p>
      <button type="button" className="btn ghost small logout" onClick={logout}>{t('logout')}</button>
    </section>
  )
}
