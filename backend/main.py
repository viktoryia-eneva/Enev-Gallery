"""ENEV Gallery API – „Спомени от пътя“.

Two kinds of callers:
  public  anyone with the link; sees published albums only
  admin   the one admin login (Bearer token); sees finished trips and drafts

Trips are read from the Management System table (SRC) – only their name and
dates – and never changed. Everything the gallery writes goes to APP tables.
"""
from contextlib import asynccontextmanager

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import auth
import trips
from config import setting
from database import APP, SRC, close_pool, get_connection

FRONTEND_URL = setting("GALLERY_FRONTEND_URL", "http://localhost:5173").rstrip("/")
# Trips before this day are never offered for an album (the gallery starts in 2026)
FIRST_DAY = trips.parse_day(setting("GALLERY_FIRST_DAY", "2026-01-01"))


@asynccontextmanager
async def lifespan(_app):
    yield
    close_pool()


app = FastAPI(
    title="ENEV Gallery",
    lifespan=lifespan,
    docs_url="/docs" if setting("GALLERY_ENABLE_DOCS") == "1" else None,
    redoc_url=None,
    openapi_url="/openapi.json" if setting("GALLERY_ENABLE_DOCS") == "1" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted({"http://localhost:5173", FRONTEND_URL}),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
    expose_headers=["Retry-After"],
)


@app.middleware("http")
async def safety_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith(("/admin", "/auth")):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


# ---------------------------------------------------------------------------
# Access
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


def client_address(request: Request) -> str:
    # Behind Render's proxy the real address is the last X-Forwarded-For entry
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def require_admin(authorization: str | None = Header(default=None)):
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token or not auth.verify_access_token(token):
        raise HTTPException(status_code=401, detail="Authentication required")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/auth/login")
def login(body: LoginRequest, request: Request):
    client = client_address(request)
    wait = auth.retry_after(client)
    if wait:
        raise HTTPException(status_code=429, detail="Too many failed attempts",
                            headers={"Retry-After": str(wait)})
    if not auth.verify_login(body.email, body.password):
        auth.record_failure(client)
        raise HTTPException(status_code=401, detail="Wrong email or password")
    auth.clear_failures(client)
    return {"access_token": auth.create_access_token(), "token_type": "bearer"}


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

def album_state(row: dict) -> str:
    """'empty' (no photos yet), 'draft' or 'published'."""
    if row["status"] == "published":
        return "published"
    return "draft" if row["photo_count"] else "empty"


@app.get("/admin/trips", dependencies=[Depends(require_admin)])
def admin_trips():
    """Finished trips from the Management System, newest first, with the state
    of their album. Trips still on the road or in the future are left out."""
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT t.id, t.destination, t.departure_date, t.return_date,
                   a.slug, coalesce(a.status, 'draft') AS status,
                   (SELECT count(*) FROM {APP}.photos p WHERE p.trip_id = t.id) AS photo_count
            FROM {SRC}.trips t
            LEFT JOIN {APP}.albums a ON a.trip_id = t.id
            """
        ).fetchall()

    today = trips.today()
    result = []
    for row in rows:
        last = trips.last_day(row)
        if last is None or not trips.is_over(row, today):
            continue
        if FIRST_DAY and last < FIRST_DAY:
            continue
        result.append({
            "trip_id": row["id"],
            "destination": row["destination"],
            "departure_date": trips.parse_day(row["departure_date"]),
            "return_date": trips.parse_day(row["return_date"]),
            "slug": row["slug"],
            "state": album_state(row),
            "photo_count": row["photo_count"],
        })
    result.sort(key=lambda r: (r["departure_date"] or FIRST_DAY, r["trip_id"]), reverse=True)
    return result


@app.post("/admin/trips/{trip_id}/album", dependencies=[Depends(require_admin)])
def open_album(trip_id: int):
    """Start (or return) the album of a finished trip. It stays a draft."""
    with get_connection() as connection:
        trip = connection.execute(
            f"SELECT id, destination, departure_date, return_date FROM {SRC}.trips WHERE id = %s",
            (trip_id,),
        ).fetchone()
        if trip is None:
            raise HTTPException(status_code=404, detail="Trip not found")
        if not trips.is_over(trip):
            raise HTTPException(status_code=409, detail="The trip is not over yet")

        existing = connection.execute(
            f"SELECT slug, status FROM {APP}.albums WHERE trip_id = %s", (trip_id,)
        ).fetchone()
        if existing:
            return {"trip_id": trip_id, **existing}

        base = trips.make_slug(trip["destination"], trip["departure_date"])
        slug, n = base, 1
        while connection.execute(
            f"SELECT 1 FROM {APP}.albums WHERE slug = %s", (slug,)
        ).fetchone():
            n += 1
            slug = f"{base}-{n}"
        try:
            connection.execute(
                f"INSERT INTO {APP}.albums (trip_id, slug) VALUES (%s, %s)", (trip_id, slug)
            )
        except psycopg.errors.UniqueViolation:
            raise HTTPException(status_code=409, detail="Try again")
    return {"trip_id": trip_id, "slug": slug, "status": "draft"}


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------

PUBLIC_ALBUM = f"""
    SELECT a.trip_id, a.slug, t.destination, t.departure_date, t.return_date,
           a.subtitle_bg, a.subtitle_en, a.cover_photo_id, a.published_at,
           pl.name_bg, pl.name_en, pl.country_bg, pl.country_en, pl.lat, pl.lng,
           (SELECT count(*) FROM {APP}.photos p WHERE p.trip_id = a.trip_id) AS photo_count
    FROM {APP}.albums a
    JOIN {SRC}.trips t ON t.id = a.trip_id
    LEFT JOIN {APP}.places pl ON pl.id = a.place_id
    WHERE a.status = 'published'
"""


def public_album(row: dict) -> dict:
    return {
        "slug": row["slug"],
        "destination": row["destination"],
        "departure_date": trips.parse_day(row["departure_date"]),
        "return_date": trips.parse_day(row["return_date"]),
        "subtitle": {"bg": row["subtitle_bg"], "en": row["subtitle_en"]},
        "place": None if row["lat"] is None else {
            "name": {"bg": row["name_bg"], "en": row["name_en"]},
            "country": {"bg": row["country_bg"], "en": row["country_en"]},
            "lat": row["lat"],
            "lng": row["lng"],
        },
        "cover_photo_id": row["cover_photo_id"],
        "photo_count": row["photo_count"],
    }


@app.get("/public/albums")
def public_albums():
    """Every published album, for the map."""
    with get_connection() as connection:
        rows = connection.execute(PUBLIC_ALBUM + " ORDER BY t.departure_date DESC").fetchall()
    return [public_album(row) for row in rows]


@app.get("/public/albums/{slug}")
def public_album_page(slug: str):
    with get_connection() as connection:
        row = connection.execute(PUBLIC_ALBUM + " AND a.slug = %s", (slug,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Album not found")
        photos = connection.execute(
            f"""
            SELECT id, width, height, download_count FROM {APP}.photos
            WHERE trip_id = %s ORDER BY position, created_at
            """,
            (row["trip_id"],),
        ).fetchall()
    return {**public_album(row), "photos": photos}
