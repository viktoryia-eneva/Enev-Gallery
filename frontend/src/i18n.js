// Bulgarian and English. The browser remembers the choice. Every text the
// app shows lives here; screens call t('key') or t('key', { n: 3 }).
import { useSyncExternalStore } from 'react'

const STRINGS = {
  bg: {
    // common
    brandName: 'Спомени от пътя', company: 'Enev Group Holiday',
    soon: 'Скоро тук ще има спомени…', adminTitle: 'Админ',
    back: 'Назад', cancel: 'Откажи', loading: 'Зарежда…', logout: 'Изход', language: 'Език',
    // errors
    errOffline: 'Няма връзка с интернет. Опитай пак след малко.',
    errTooMany: ({ min }) => `Твърде много грешни опити. Опитай пак след ${min} мин.`,
    errLogin: 'Грешен имейл или парола.',
    errGeneric: 'Нещо се обърка. Опитай пак.',
    errNotPhoto: ({ name }) => `„${name}“ не е снимка, която може да се качи.`,
    errNotVideo: ({ name }) => `„${name}“ не е видео, което може да се качи (до 3 минути, MP4 или MOV).`,
    errVideoTooBig: ({ name }) => `„${name}“ е твърде голямо видео (до 300 MB).`,
    // login
    welcome: 'Добре дошла',
    loginLede: 'Влез, за да качиш снимките от екскурзиите.',
    email: 'Имейл', password: 'Парола',
    showPassword: 'Покажи паролата', hidePassword: 'Скрий паролата',
    signingIn: 'Влизане…', signIn: 'Влез',
    // trips
    hello: 'Добре дошла!',
    waitingCount: ({ n }) => (n === 1 ? '1 екскурзия чака снимки' : `${n} екскурзии чакат снимки`),
    noneWaiting: 'Всички екскурзии имат снимки ✓',
    waiting: 'Чакат снимки', published: 'Публикувани',
    stateEmpty: 'Без снимки', stateDraft: 'Чернова', statePublished: 'На картата',
    photos: ({ n }) => (n === 1 ? '1 снимка' : `${n} снимки`),
    fromManagement: 'Екскурзиите идват сами от Management System, след като се върнат.',
    noTrips: 'Още няма приключили екскурзии.',
    // album
    allTrips: 'Всички екскурзии',
    placeFound: ({ place }) => `${place} · намерена сама на картата ✓`,
    placeSet: ({ place }) => `${place} ✓`,
    whereIsIt: 'Къде е това?',
    whereHint: 'Не намерих мястото само. Напиши града или мястото, например „Рилски манастир“.',
    place: 'Място', savePlace: 'Запази',
    errPlaceNotFound: 'Не намерих такова място. Опитай с името на най-близкия град.',
    addPhotos: 'Добави снимки и видео', addPhotosHint: 'от галерията на телефона или от компютъра',
    uploading: ({ done, total }) => `Качване… ${done} / ${total}`,
    uploadedAll: ({ n }) => (n === 1 ? 'Качено ✓' : `Качени са всичките ${n} ✓`),
    failedSome: ({ n }) => (n === 1 ? '1 файл не се качи.' : `${n} файла не се качиха.`),
    retry: 'Опитай пак',
    autoTitle: 'Става само:',
    autoLogo: 'Логото се слага долу вдясно',
    autoSize: 'Снимките се оразмеряват',
    autoGps: 'Мястото от телефона (GPS) се маха',
    autoVideo: 'Видеата отиват както са, до 3 минути',
    videos: ({ n }) => (n === 1 ? '1 видео' : `${n} видеа`),
    removeVideo: 'Махни видеото', removeVideoQuestion: 'Да махна ли видеото?',
    autoPlace: ({ place }) => `Мястото на картата: ${place}`,
    pickCover: 'Избери корица ★ · махни ненужните ✕',
    cover: 'Корица', makeCover: 'Направи я корица', removePhoto: 'Махни снимката',
    removeQuestion: 'Да махна ли снимката?',
    removeText: 'Изчезва от галерията веднага, също и ако албумът е публикуван. Не може да се върне.',
    remove: 'Махни', removed: 'Махнато е.',
    noPhotosYet: 'Още няма снимки. Добави ги от бутона горе.',
    publish: 'Публикувай на картата', publishing: 'Публикуване…',
    needPhotos: 'Добави поне една снимка или видео.',
    needPlace: 'Първо кажи къде е това на картата.',
    // published
    publishedBox: 'Публикувана! Вече е на картата.',
    fbPreview: 'Така ще излезе във Фейсбук',
    soFar: 'Досега', views: 'отваряния', downloads: 'изтеглени', shares: 'споделяния',
    copyLink: 'Копирай линк за Фейсбук',
    copied: 'Линкът е копиран. Постави го в поста.',
    copyFailed: 'Не успях да копирам. Задръж върху линка и го копирай.',
    addMore: 'Добави още снимки или видео', managePhotos: 'Снимките',
    seeMap: 'Виж картата', seeMapHint: 'Всички публикувани пътувания, както ги виждат хората',
    hideFromMap: 'Скрий от картата',
    hideQuestion: 'Да скрия ли албума от картата?',
    hideText: 'Хората няма да го виждат, докато не го публикуваш отново. Снимките остават.',
    hide: 'Скрий', hidden: 'Албумът е скрит от картата.',
    // public
    tagline: 'Снимки от всички наши екскурзии',
    tripsThisYear: ({ year }) => `пътуванията ни през ${year}`,
    sofiaStart: 'София · оттук тръгваме',
    pickPhoto: 'Избери снимка и тръгваме…',
    searchCity: 'Търси град…', searchLabel: 'Търси град на картата',
    farther: ({ names }) => `Още по-далеч: ${names} ↗`, backHome: '← Обратно към България',
    allJourneys: '← Всички пътувания', toMap: '← Картата', mapButton: 'Виж картата', mapButtonSub: 'с всички наши пътувания',
    watchVideo: 'Видео от пътуването', watchVideoButton: '▶ Гледай видеото', downloadVideo: 'Изтегли видеото',
    viewPhotos: 'Разгледай снимките', downloadAll: 'Изтегли всички', share: 'Сподели',
    tripsHere: ({ n }) => `${n} екскурзии тук`, zoomCloser: 'Приближи',
    allPhotos: 'Всички снимки', tapPhoto: 'Цъкни снимка, за да я отвориш и изтеглиш',
    byOrder: 'По ред', mostDownloaded: 'Най-изтегляни',
    findYourself: 'Намери себе си и си вземи спомена ✦',
    moreMemories: 'Още спомени от пътя', moreHint: 'Всички наши екскурзии на картата. Цъкни град.',
    nextTrips: 'Къде отиваме следващия път?', nextHint: 'Виж новите ни екскурзии и ела с нас.',
    downloadPhoto: 'Изтегли снимката', close: 'Затвори', prev: 'Предишна снимка', next: 'Следваща снимка',
    photoOf: ({ i, n }) => `${i} / ${n}`, swipeHint: '‹ плъзни за следващата ›',
    notFound: 'Не намерих такъв албум. Може би още не е публикуван.',
    emptyMap: 'Скоро тук ще има спомени…',
    downloads: 'изтеглени', footer: 'Снимките са с логото на Enev Group Holiday',
    mapAttribution: 'Карта',
  },
  en: {
    brandName: 'Memories from the Road', company: 'Enev Group Holiday',
    soon: 'Memories are on their way…', adminTitle: 'Admin',
    back: 'Back', cancel: 'Cancel', loading: 'Loading…', logout: 'Log out', language: 'Language',
    errOffline: 'No internet connection. Try again in a moment.',
    errTooMany: ({ min }) => `Too many wrong tries. Try again in ${min} min.`,
    errLogin: 'Wrong email or password.',
    errGeneric: 'Something went wrong. Try again.',
    errNotPhoto: ({ name }) => `"${name}" is not a photo that can be uploaded.`,
    errNotVideo: ({ name }) => `"${name}" is not a video that can be uploaded (up to 3 minutes, MP4 or MOV).`,
    errVideoTooBig: ({ name }) => `"${name}" is too big a video (up to 300 MB).`,
    welcome: 'Welcome',
    loginLede: 'Sign in to upload the photos from the trips.',
    email: 'Email', password: 'Password',
    showPassword: 'Show password', hidePassword: 'Hide password',
    signingIn: 'Signing in…', signIn: 'Sign in',
    hello: 'Welcome!',
    waitingCount: ({ n }) => (n === 1 ? '1 trip is waiting for photos' : `${n} trips are waiting for photos`),
    noneWaiting: 'Every trip has its photos ✓',
    waiting: 'Waiting for photos', published: 'Published',
    stateEmpty: 'No photos', stateDraft: 'Draft', statePublished: 'On the map',
    photos: ({ n }) => (n === 1 ? '1 photo' : `${n} photos`),
    fromManagement: 'Trips come from the Management System by themselves once they are back.',
    noTrips: 'No finished trips yet.',
    allTrips: 'All trips',
    placeFound: ({ place }) => `${place} · found on the map ✓`,
    placeSet: ({ place }) => `${place} ✓`,
    whereIsIt: 'Where is this?',
    whereHint: 'I could not find the place. Type the town or the place, e.g. "Rila Monastery".',
    place: 'Place', savePlace: 'Save',
    errPlaceNotFound: 'No such place found. Try the name of the nearest town.',
    addPhotos: 'Add photos and videos', addPhotosHint: 'from the phone gallery or the computer',
    uploading: ({ done, total }) => `Uploading… ${done} / ${total}`,
    uploadedAll: ({ n }) => (n === 1 ? 'Uploaded ✓' : `All ${n} uploaded ✓`),
    failedSome: ({ n }) => (n === 1 ? '1 file did not upload.' : `${n} files did not upload.`),
    retry: 'Try again',
    autoTitle: 'Happens by itself:',
    autoLogo: 'The logo goes bottom right',
    autoSize: 'Photos are resized',
    autoGps: "The phone's location (GPS) is removed",
    autoVideo: 'Videos go as they are, up to 3 minutes',
    videos: ({ n }) => (n === 1 ? '1 video' : `${n} videos`),
    removeVideo: 'Remove the video', removeVideoQuestion: 'Remove this video?',
    autoPlace: ({ place }) => `Place on the map: ${place}`,
    pickCover: 'Pick a cover ★ · remove what you do not need ✕',
    cover: 'Cover', makeCover: 'Make it the cover', removePhoto: 'Remove the photo',
    removeQuestion: 'Remove this photo?',
    removeText: 'It leaves the gallery at once, also if the album is published. It cannot be brought back.',
    remove: 'Remove', removed: 'Removed.',
    noPhotosYet: 'No photos yet. Add them with the button above.',
    publish: 'Publish on the map', publishing: 'Publishing…',
    needPhotos: 'Add at least one photo or video.',
    needPlace: 'First say where this is on the map.',
    publishedBox: 'Published! It is on the map now.',
    fbPreview: 'This is how it will look on Facebook',
    soFar: 'So far', views: 'opened', downloads: 'downloaded', shares: 'shared',
    copyLink: 'Copy link for Facebook',
    copied: 'Link copied. Paste it in the post.',
    copyFailed: 'Could not copy. Press and hold the link to copy it.',
    addMore: 'Add more photos or videos', managePhotos: 'Photos',
    seeMap: 'See the map', seeMapHint: 'Every published trip, as people see it',
    hideFromMap: 'Hide from the map',
    hideQuestion: 'Hide the album from the map?',
    hideText: 'People will not see it until you publish it again. The photos stay.',
    hide: 'Hide', hidden: 'The album is hidden from the map.',
    tagline: 'Photos from all our trips',
    tripsThisYear: ({ year }) => `our trips in ${year}`,
    sofiaStart: 'Sofia · where we set off',
    pickPhoto: 'Pick a photo and off we go…',
    searchCity: 'Find a town…', searchLabel: 'Find a town on the map',
    farther: ({ names }) => `Further away: ${names} ↗`, backHome: '← Back to Bulgaria',
    allJourneys: '← All trips', toMap: '← The map', mapButton: 'See the map', mapButtonSub: 'of all our trips',
    watchVideo: 'Video from the trip', watchVideoButton: '▶ Watch the video', downloadVideo: 'Download the video',
    viewPhotos: 'See the photos', downloadAll: 'Download all', share: 'Share',
    tripsHere: ({ n }) => `${n} trips here`, zoomCloser: 'Zoom in',
    allPhotos: 'All photos', tapPhoto: 'Tap a photo to open and download it',
    byOrder: 'In order', mostDownloaded: 'Most downloaded',
    findYourself: 'Find yourself and keep the memory ✦',
    moreMemories: 'More memories from the road', moreHint: 'All our trips on the map. Pick a town.',
    nextTrips: 'Where are we going next?', nextHint: 'See our new trips and come along.',
    downloadPhoto: 'Download the photo', close: 'Close', prev: 'Previous photo', next: 'Next photo',
    photoOf: ({ i, n }) => `${i} / ${n}`, swipeHint: '‹ swipe for the next one ›',
    notFound: 'No such album. Maybe it is not published yet.',
    emptyMap: 'Memories are on their way…',
    footer: 'The photos carry the Enev Group Holiday logo',
    mapAttribution: 'Map',
  },
}

const KEY = 'gallery_lang'
let lang = localStorage.getItem(KEY) === 'en' ? 'en' : 'bg'
const listeners = new Set()
document.documentElement.lang = lang

export function t(key, vars) {
  const entry = STRINGS[lang][key] ?? STRINGS.bg[key] ?? key
  return typeof entry === 'function' ? entry(vars ?? {}) : entry
}

export const locale = () => (lang === 'en' ? 'en-GB' : 'bg-BG')
export const getLang = () => lang

export function setLang(next) {
  if (next === lang) return
  lang = next
  localStorage.setItem(KEY, next)
  document.documentElement.lang = next
  for (const listener of listeners) listener()
}

export function useLang() {
  return useSyncExternalStore((listener) => {
    listeners.add(listener)
    return () => listeners.delete(listener)
  }, getLang)
}

// "14–16 ноември 2026" / "21 ноември 2026"
export function tripDates(from, to) {
  const day = (iso) => new Date(`${iso}T12:00:00`)
  const full = { day: 'numeric', month: 'long', year: 'numeric' }
  if (!from) return ''
  if (!to || to === from) return day(from).toLocaleDateString(locale(), full)
  const a = day(from)
  const b = day(to)
  if (a.getMonth() === b.getMonth() && a.getFullYear() === b.getFullYear()) {
    return `${a.getDate()}–${b.toLocaleDateString(locale(), full)}`
  }
  return `${a.toLocaleDateString(locale(), { day: 'numeric', month: 'long' })} – ${b.toLocaleDateString(locale(), full)}`
}

// "0:32", "1:05"
export const videoLength = (seconds) => {
  const whole = Math.round(seconds)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

// The place name in the chosen language
export const placeName = (place) => (place ? place.name[lang] || place.name.bg : '')
export const countryName = (place) => (place ? place.country[lang] || place.country.bg : '')

// A trip named just after its town ("Истанбул") is shown in the page's
// language ("Istanbul"); longer names stay as the office wrote them
export const tripName = (album) =>
  album.place && album.destination.trim().toLowerCase() === album.place.name.bg.trim().toLowerCase()
    ? placeName(album.place)
    : album.destination
