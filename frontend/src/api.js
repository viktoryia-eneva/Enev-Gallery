// Talks to the ENEV Gallery API. The admin keeps a login token in this
// browser; nothing else is stored.

// Built for the live site the API sits on the same address under /api;
// while developing it is the demo API on port 8003
const BASE = (import.meta.env.VITE_API_URL || (import.meta.env.PROD ? '/api' : 'http://localhost:8003')).replace(/\/$/, '')
// The address people open; the album link is PUBLIC_URL/<slug>
export const PUBLIC_URL = (import.meta.env.VITE_PUBLIC_URL || location.origin).replace(/\/$/, '')
const TOKEN_KEY = 'gallery_token'

export class ApiError extends Error {
  constructor(status, detail, retryAfter) {
    super(typeof detail === 'string' ? detail : 'Request failed')
    this.status = status
    this.retryAfter = retryAfter
  }
}

// Photo addresses from the API are relative to it ("/media/...")
export const media = (url) => (/^https?:/.test(url) ? url : BASE + url)
export const albumLink = (slug) => `${PUBLIC_URL}/${slug}`

export const session = {
  token: () => localStorage.getItem(TOKEN_KEY),
  save: (token) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

function loggedOut() {
  session.clear()
  window.dispatchEvent(new Event('gallery:logout'))
}

async function request(path, { method = 'GET', body, auth = true } = {}) {
  let response
  try {
    response = await fetch(BASE + path, {
      method,
      headers: {
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(auth && session.token() ? { Authorization: `Bearer ${session.token()}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'offline')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 401 && auth) loggedOut()
    throw new ApiError(response.status, data?.detail, Number(response.headers.get('Retry-After')) || 0)
  }
  return data
}

export async function login(email, password) {
  const data = await request('/auth/login', { method: 'POST', body: { email, password }, auth: false })
  session.save(data.access_token)
}

export const logout = loggedOut

export const admin = {
  trips: () => request('/admin/trips'),
  open: (tripId) => request(`/admin/trips/${tripId}/album`, { method: 'POST' }),
  album: (tripId) => request(`/admin/trips/${tripId}`),
  setPlace: (tripId, text) => request(`/admin/trips/${tripId}/place`, { method: 'PUT', body: { text } }),
  setCover: (tripId, photoId) => request(`/admin/trips/${tripId}/cover`, { method: 'PUT', body: { photo_id: photoId } }),
  remove: (photoId) => request(`/admin/photos/${photoId}`, { method: 'DELETE' }),
  removeVideo: (videoId) => request(`/admin/videos/${videoId}`, { method: 'DELETE' }),
  publish: (tripId) => request(`/admin/trips/${tripId}/publish`, { method: 'POST' }),
  unpublish: (tripId) => request(`/admin/trips/${tripId}/unpublish`, { method: 'POST' }),
}

// One photo or video upload with progress (fetch cannot report upload
// progress); kind is 'photos' or 'videos'
export function uploadFile(tripId, kind, blob, name, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${BASE}/admin/trips/${tripId}/${kind}`)
    xhr.setRequestHeader('Authorization', `Bearer ${session.token()}`)
    xhr.upload.onprogress = (event) => event.lengthComputable && onProgress?.(event.loaded / event.total)
    xhr.onload = () => {
      let data = null
      try { data = JSON.parse(xhr.responseText) } catch { /* not JSON */ }
      if (xhr.status >= 200 && xhr.status < 300) return resolve(data)
      if (xhr.status === 401) loggedOut()
      reject(new ApiError(xhr.status, data?.detail))
    }
    xhr.onerror = () => reject(new ApiError(0, 'offline'))
    const form = new FormData()
    form.append('file', blob, name)
    xhr.send(form)
  })
}

export function errorText(error, t) {
  if (error?.status === 0) return t('errOffline')
  if (error?.status === 429) return t('errTooMany', { min: Math.max(1, Math.ceil((error.retryAfter || 60) / 60)) })
  return t('errGeneric')
}

// ---- public ------------------------------------------------------------------

export const SITE_URL = 'https://enevgroup.com'
export const FACEBOOK_URL = 'https://www.facebook.com/people/Enev-Group-Holiday/61578343551577/'

export const gallery = {
  albums: () => request('/public/albums', { auth: false }),
  album: (slug) => request(`/public/albums/${encodeURIComponent(slug)}`, { auth: false }),
  count: (slug, what) => request(`/public/albums/${encodeURIComponent(slug)}/${what}`, { method: 'POST', auth: false }).catch(() => null),
  downloadUrl: (photoId) => `${BASE}/public/photos/${photoId}/download`,
  videoDownloadUrl: (videoId) => `${BASE}/public/videos/${videoId}/download`,
  zipUrl: (slug) => `${BASE}/public/albums/${encodeURIComponent(slug)}/zip`,
}
