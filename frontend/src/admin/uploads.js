// Getting photos from the phone to the server without wasting mobile data:
// each photo is made at most 2560 px on this device first (the server does
// the logo), then sent two at a time.
import { uploadPhoto } from '../api.js'

const SIDE = 2560
const AT_ONCE = 2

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

// Uploads files; onEach(photo) after every success, onProgress(done, total)
// as bytes move. Returns the files that failed, with their errors.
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
        const blob = await shrink(file)
        const name = file.name.replace(/\.[^.]+$/, '') + '.jpg'
        const photo = await uploadPhoto(tripId, blob, name, (part) => {
          share[index] = Math.min(part, 0.99)
          report()
        })
        share[index] = 1
        onEach(photo)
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
