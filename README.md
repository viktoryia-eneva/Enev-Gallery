# ENEV Gallery – „Спомени от пътя“

A photo gallery for Enev Group Holiday trips, built around a real map. Every trip is a polaroid pinned on a map of Bulgaria and its neighbours; opening a trip flies the camera down over the city and shows its photos. People who were on the trip can download any photo, or all of them at once, each carrying the Enev Group logo.

The agency posts one link per trip on Facebook. That link opens the trip's album first, with the map of all trips below it.

## Two parts
- **Public gallery** (no login): the map, the trip album, full-screen photos, single and ZIP downloads, sharing, BG / EN.
- **Admin** (one person, email and password): picks a finished trip, uploads its photos, picks a cover, publishes, and copies the Facebook link. The logo, resizing and the map position happen on their own.

## How it fits with the Management System
Trips are not typed in twice. The gallery reads them from the Enev Group Management System database (Supabase PostgreSQL) through a limited role that can see **only the trip name and dates** – never passengers, EGN numbers, phones or prices. Everything the gallery owns lives in its own `gallery` schema.

## Design
Approved sketches are in [`docs/design/kartinki/ekrani`](docs/design/kartinki/ekrani): gold-and-teal map in the colours of the logo, polaroid pins, satellite arrival over the city, the album, the full-screen photo, phone views and the admin screens. [`docs/design/mock.html`](docs/design/mock.html) and [`docs/design/screens.html`](docs/design/screens.html) are the throwaway pages the pictures were taken from; the photos in them are placeholders.

## Planned stack
- **Backend:** Python, FastAPI, on Render. Burns the logo into each photo on upload (Pillow), finds the destination on the map once and remembers it, serves per-trip Open Graph tags for Facebook previews.
- **Photos:** Cloudflare R2 (no fee for downloads).
- **Frontend:** React + Vite, MapLibre GL with OpenFreeMap tiles, BG / EN.

## Status
- [x] Idea and design approved
- [x] Database schema, limited role, first API routes and tests
- [x] Upload, logo and map position (files kept locally until Cloudflare R2)
- [x] Admin screens (phone first, BG / EN)
- [x] Public gallery: map, satellite arrival, album, full-screen photo, single and ZIP downloads, sharing
- [x] Facebook previews, BG / EN, phone check
- [x] Go-live preparation: Cloudflare R2 storage, Docker image, Render blueprint, start-up checks (see `docs/PUSKANE.md`)
- [ ] Accounts, real database, domain and the live check
