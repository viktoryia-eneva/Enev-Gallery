// Getting photos and videos from the phone to the server without wasting
// mobile data: each photo is made at most 2560 px on this device first (the
// server does the logo); a video goes as it is. Two files at a time.
import { uploadFile } from '../api.js'

const SIDE = 2560
const AT_ONCE = 2
// As on the server (videos.py): a 30 s phone clip is 30-50 MB
export const MAX_VIDEO_BYTES = 300 * 1024 * 1024

export const isVideo = (file) => file.type.startsWith('video/') || /\.(mp4|mov|m4v)$/i.test(file.name)

export async function shrink(file) {
  try {
    // Turned upright from the phone's EXIF ('from-image' is the default)
    const bitmap = await createImageBitmap(file)
    const scale = Math.min(1, SIDE / Math.max(bitmap.width, bitmap.height))
    if (scale === 1 && file.size < 3_000_000 && file.type === 'image/jpeg') {
      bitmap.close()
      return file
    }
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    bitmap.close()
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
    return blob || file
  } catch {
    // Formats this browser cannot draw go as they are; the server decides
    return file
  }
}

// Uploads files; onEach(item, kind) after every success ('photos' or
// 'videos'), onProgress(done, total) as bytes move. Returns the files that
// failed, with their errors.
export async function uploadAll(tripId, files, { onEach, onProgress }) {
  const total = files.length
  const share = new Array(total).fill(0)
  const failed = []
  let next = 0

  const report = () => onProgress(share.reduce((a, b) => a + b, 0), total)

  async function worker() {
    while (next < total) {
      const index = next++
      const file = files[index]
      try {
        const progress = (part) => {
          share[index] = Math.min(part, 0.99)
          report()
        }
        if (isVideo(file)) {
          if (file.size > MAX_VIDEO_BYTES) throw Object.assign(new Error('too big'), { status: 413 })
          onEach(await uploadFile(tripId, 'videos', file, file.name, progress), 'videos')
        } else {
          const blob = await shrink(file)
          const name = file.name.replace(/\.[^.]+$/, '') + '.jpg'
          onEach(await uploadFile(tripId, 'photos', blob, name, progress), 'photos')
        }
        share[index] = 1
      } catch (error) {
        share[index] = 1
        failed.push({ file, error })
      }
      report()
    }
  }

  await Promise.all(Array.from({ length: Math.min(AT_ONCE, total) }, worker))
  return failed
}
