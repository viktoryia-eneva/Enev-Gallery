// Sharing a trip: the phone's own share sheet where there is one (Facebook,
// Viber, Messenger…), otherwise Facebook's share page.
import { albumLink, gallery } from '../api.js'
import { t } from '../i18n.js'

export async function shareAlbum(album) {
  const url = albumLink(album.slug)
  gallery.count(album.slug, 'share')
  if (navigator.share) {
    try {
      await navigator.share({ title: `${album.destination} · ${t('brandName')}`, url })
      return
    } catch (error) {
      if (error?.name === 'AbortError') return
    }
  }
  window.open(`https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`, '_blank', 'noopener,width=640,height=560')
}
