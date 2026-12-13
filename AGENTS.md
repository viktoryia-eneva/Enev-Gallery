# ENEV Gallery – agent guide

Read this file at the start of every session. It is the project map and the rules that always apply.

## What this is
„Спомени от пътя“ – a public map gallery of Enev Group Holiday trip photos, plus a small admin used by one person (the owner's aunt) to upload photos. See `README.md` for the full picture.

## Decisions already made (do not reopen without the owner)
- Separate app, separate repo. Only the aunt has admin access. Guides and Bus Check have nothing to do with it.
- Trips come from the Management System database. The gallery reads **only** the trip name and dates (`trips`: id, destination, departure_date, return_date). Never passengers, EGN, phones, prices, payments.
- The map place is found automatically from the destination text. Only when it is not a recognisable place, the admin is asked once ("Къде е това?") and the answer is remembered.
- On upload every photo gets the logo bottom-right, burned into the file. Originals without the logo are **not** kept.
- No hidden / link-only trips. Photos stay until deleted. Deleting a photo on request must be one tap (GDPR).
- One link per trip: album on top, map of all trips below. A general link opens the map.
- Languages: Bulgarian and English.
- "Виж следващите ни екскурзии" goes to https://enevgroup.com **and** to the agency's Facebook page.
- Name: „Спомени от пътя“. Address: https://gallery.enevgroup.com (DNS in Netlify). Render free plan. The admin is installable on the phone (manifest on `/admin` pages only). Trips with several cities: not decided yet.

## Look (approved, see `docs/design/kartinki/ekrani`)
- Colours from the logo: deep teal `#0e4f5c` / `#08343d`, gold `#e4a366`, cream `#fff5e8`, paper `#f3eadb`, water `#2f6878`.
- Fonts: Lora (headings), Manrope (text), Marck Script (handwritten captions on polaroids).
- Map: real map (OpenStreetMap data via OpenFreeMap), recoloured gold-and-teal, zoomed on Bulgaria and neighbours, labels in Bulgarian (English in EN), no regional labels. Far trips are reached by a "Още по-далеч" button.
- **No route lines** from Sofia. **No year filter** until trips span more than one year (they started in 2026).
- Trips are polaroids with a pin, handwritten city name and photo count. Close polaroids must group on phones so they never cover each other or Sofia.
- Opening a trip: camera flies down over the city (satellite), photos float above it as polaroids, card with "Разгледай снимките".
- Map attribution (© OpenStreetMap, OpenFreeMap, and Esri for the satellite) must stay visible.
- Satellite: Esri World Imagery. For the live site use a free ArcGIS developer key (2 million tiles a month) via `VITE_SATELLITE_TILES`; the keyless address is only for building. MapTiler's free plan is non-commercial, so it is not an option.

## Map
| Path | What |
| --- | --- |
| `backend/main.py` | API: `/auth/login`, admin routes (Bearer), public routes |
| `backend/schema.py` | Gallery tables (`places`, `albums`, `photos`), role grants, row-level security; `READ_COLUMNS` is the only Management data the app may read |
| `backend/setup_db.py` | Sets up the TEST database; the real one only with `--real` (always `--dry-run` first, and only after the owner says yes) |
| `backend/trips.py` | Trip dates ("is it over?") and readable links (`krayova-2026-11-14`) |
| `backend/server.py` | The live site: built web app + API under `/api` on one address; writes the Facebook/Viber tags (title, dates, 1200x630 picture) into each album page |
| `backend/photos.py` | Upload processing: upright, max 2560 px, logo burned in bottom-right, 800 px thumb, all metadata (GPS) dropped |
| `backend/videos.py` | Video upload: checked with FFprobe, re-packed by FFmpeg without re-encoding (faststart, all metadata/GPS dropped), poster still; up to 3 min / 300 MB |
| `backend/places.py` | Finds a destination on the map once (OpenStreetMap Nominatim, 1 request/s, only the destination text is sent) |
| `backend/check_r2.py` | Checks the R2 keys in local-secrets.txt (save, read, delete a test file; never prints keys) |
| `backend/storage.py` | Photo and video files (videos served in parts for Safari): a local folder (`backend/media`, served at `/media`) while building; a private Cloudflare R2 bucket (`GALLERY_R2_*`) live, still served at `/api/media` |
| `Dockerfile`, `render.yaml` | The live site as one Docker service on Render; secrets only in the Render dashboard |
| `docs/PUSKANE.md` | Go-live checklist in order (accounts, real database, Render, domain, checks) |
| `backend/assets/logo.png` | The round logo burned into photos; made by `tools/make_logo.py` from `docs/design/logo.webp` |
| `backend/auth.py` | Admin login (email + Argon2 hash), tokens, lockout after wrong tries |
| `backend/config.py` | Reads settings from the environment or `backend/local-secrets.txt` |
| `backend/tests/` | Tests; the database ones run on the TEST Supabase project only (`gallery_pytest*` schemas) |
| `backend/demo_db.py`, `run_demo.py` | Made-up demo trips on the TEST project (`gallery_demo*` schemas) and the API on them (port 8003, login admin@demo.test, password `GALLERY_DEMO_PASSWORD` in local-secrets.txt) |
| `frontend/` | The web app (React + Vite, port 5175). `/admin` is the aunt's app, `/` the map, `/<slug>` a trip's album, `/?trip=<slug>` lands over that town |
| `frontend/src/admin/` | Admin screens: `Login`, `Trips` (finished trips), `Album` (upload, cover, place, publish, link); `uploads.js` shrinks photos on the phone and sends two at a time |
| `frontend/src/public/` | Public side: `Home` (full-screen map), `AlbumPage` (`/<slug>`: album on top, map below, next trips), `GalleryMap` (polaroids stacked by their real size, satellite arrival), `Lightbox`, `mapStyle.js` (gold-and-teal recolour, labels in BG / EN, hidden region and road labels), `share.js` |
| `backend/demo_photos.py` | Fills the demo trips with free sample photos and publishes them |
| `frontend/src/i18n.js` | Every text in BG and EN; screens call `t('key')` |
| `docs/design/` | Approved design pictures and the throwaway sketch pages |
| `docs/RESHENIYA.md` | Decisions log, one short entry per finished step |

## Commands
- Once: `cd backend; python -m venv .venv; .venv\Scripts\python -m pip install -r requirements-dev.txt`
- Tests: `cd backend; .venv\Scripts\python -m pytest -q tests` (database tests need `GALLERY_TEST_ADMIN_URL`, the TEST project's postgres address)
- Set up the TEST database: `cd backend; .venv\Scripts\python setup_db.py [--dry-run]` (needs `GALLERY_ADMIN_DATABASE_URL`, `GALLERY_APP_DB_PASSWORD`)
- Demo: `cd backend; .venv\Scripts\python demo_db.py` (once, or to reset), `.venv\Scripts\python run_demo.py`, then `cd frontend; npm run dev` and open http://localhost:5175/admin
- Frontend build: `cd frontend; npm run build` (settings: `VITE_API_URL` (default `/api`), `VITE_PUBLIC_URL`, `VITE_SATELLITE_TILES`)
- Whole site as it runs live, on demo data: build the frontend, then `cd backend; .venv\Scripts\python run_demo.py --site` and open http://localhost:8000
- Live start command: `uvicorn server:site` (settings: `GALLERY_PUBLIC_URL`, `GALLERY_DIST_DIR`; with `GALLERY_LIVE=1` it refuses to start without https, R2 and the login settings)
- Admin password hash: `cd backend; .venv\Scripts\python make_password_hash.py`
- API settings: `GALLERY_DATABASE_URL` (as `gallery_app`), `GALLERY_ADMIN_EMAIL`, `GALLERY_PASSWORD_HASH`, `GALLERY_SECRET_KEY` (32+ chars), `GALLERY_FRONTEND_URL`; optional `GALLERY_FIRST_DAY` (2026-01-01), `GALLERY_MEDIA_DIR` (backend/media), `GALLERY_ENABLE_DOCS=1` (never on Render).

## Working rules
- The owner wants ideas and design agreed before code. Ask before adding features that were not agreed.
- Commit only when the owner asks; push to `origin` (GitHub) after committing when asked.
- Never commit secrets: `backend/local-secrets.txt`, `.env*`, keys for Supabase, R2 or maps.
- Database changes are made on the TEST Supabase project first.

## Rules for all ENEV projects
**Language.** Talk to the owner in Bulgarian. Code, comments and commit messages in English.

**Modern web.** For any HTML, CSS or client-side JS work, use the `modern-web-guidance` skill first. Baseline target: **Baseline Widely available**. Prefer native platform features over custom JS or libraries.

**Design must not look AI-generated.** No generic purple gradient hero, stock copy, or three identical icon cards. Use the ENEV brand and copy that sounds like the company. Ask about the look before inventing one.

**Security and privacy.**
- The shared database holds client names, phones and EGN numbers. Never paste them into external services, logs or commits.
- Never commit secrets. Never send project data to unknown or "free" AI APIs.

**Explaining the project.** Build first, explain the whole later. When a build step is finished, say so plainly ("✅ Стъпка X е готова") and explain it in 5–6 plain sentences: what, why, and how it fits the whole. No exercises, no terminal homework, no small isolated pieces. Add the same short entry to `docs/RESHENIYA.md` (the decisions log).

**Workflow.** Plan before large changes. Ask before deleting data, changing the schema of the real database or pushing. Run the tests before saying a change is done.
