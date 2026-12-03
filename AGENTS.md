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
- Name: „Спомени от пътя“. Domain: not decided yet. Trips with several cities: not decided yet.

## Look (approved, see `docs/design/kartinki/ekrani`)
- Colours from the logo: deep teal `#0e4f5c` / `#08343d`, gold `#e4a366`, cream `#fff5e8`, paper `#f3eadb`, water `#2f6878`.
- Fonts: Lora (headings), Manrope (text), Marck Script (handwritten captions on polaroids).
- Map: real map (OpenStreetMap data via OpenFreeMap), recoloured gold-and-teal, zoomed on Bulgaria and neighbours, labels in Bulgarian (English in EN), no regional labels. Far trips are reached by a "Още по-далеч" button.
- **No route lines** from Sofia. **No year filter** until trips span more than one year (they started in 2026).
- Trips are polaroids with a pin, handwritten city name and photo count. Close polaroids must group on phones so they never cover each other or Sofia.
- Opening a trip: camera flies down over the city (satellite), photos float above it as polaroids, card with "Разгледай снимките".
- Map attribution (© OpenStreetMap, OpenFreeMap) must stay visible.

## Working rules
- The owner wants ideas and design agreed before code. Ask before adding features that were not agreed.
- Commit only when the owner asks; push to `origin` (GitHub) after committing when asked.
- Never commit secrets: `backend/local-secrets.txt`, `.env*`, keys for Supabase, R2 or maps.
- Database changes are made on the TEST Supabase project first.
