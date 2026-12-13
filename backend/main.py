"""ENEV Gallery API – „Спомени от пътя“.

Two kinds of callers:
  public  anyone with the link; sees published albums only
  admin   the one admin login (Bearer token); sees finished trips and drafts

Trips are read from the Management System table (SRC) – only their name and
dates – and never changed. Everything the gallery writes goes to APP tables.
Photo and video files go to `storage` (a folder while building, Cloudflare
R2 when live).
"""
import re
import shutil
import tempfile
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import auth
import photos as photo_files
import places
import trips
import videos as video_files
from config import setting
from database import APP, SRC, close_pool, get_connection
from storage import content_type, default_storage

FRONTEND_URL = setting("GALLERY_FRONTEND_URL", "http://localhost:5173").rstrip("/")
# Trips before this day are never offered for an album (the gallery starts in 2026)
FIRST_DAY = trips.parse_day(setting("GALLERY_FIRST_DAY", "2026-01-01"))

storage = default_storage()
if storage.local:
    storage.root.mkdir(parents=True, exist_ok=True)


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
    expose_headers=["Retry-After", "Content-Disposition"],
)


@app.middleware("http")
async def safety_headers(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/media/"):
        # A photo file never changes: a new photo always gets a new name
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    else:
        response.headers.setdefault("Cache-Control", "no-store")
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith(("/admin", "/auth")):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


# One part only ("bytes=0-99", "bytes=100-", "bytes=-500"); anything else
# gets the whole file, which is always a correct answer
BYTE_RANGE = re.compile(r"bytes=(\d+-\d*|-\d+)")

if storage.local:
    app.mount("/media", StaticFiles(directory=storage.root), name="media")
else:
    @app.get("/media/{key:path}")
    def media_file(key: str, byte_range: str | None = Header(default=None, alias="range")):
        """A photo or video from the R2 bucket, at the site's own address.
        Video players (Safari above all) ask for parts with a Range header
        and need a 206 answer with just that part."""
        wanted = BYTE_RANGE.fullmatch((byte_range or "").strip())
        try:
            found = storage.get(key, wanted.group(1) if wanted else None)
        except ValueError:
            found = None
        if found is None:
            raise HTTPException(status_code=404, detail="File not found")
        if "unsatisfiable" in found:
            raise HTTPException(status_code=416, detail="Range not satisfiable",
                                headers={"Content-Range": f"bytes */{found['unsatisfiable']}"})
        headers = {"Accept-Ranges": "bytes"}
        if found["first"] is None:
            headers["Content-Length"] = str(found["size"])
            return StreamingResponse(_read_chunks(found["body"]), media_type=content_type(key),
                                     headers=headers)
        headers["Content-Range"] = f"bytes {found['first']}-{found['last']}/{found['size']}"
        headers["Content-Length"] = str(found["last"] - found["first"] + 1)
        return StreamingResponse(_read_chunks(found["body"]), status_code=206,
                                 media_type=content_type(key), headers=headers)


# ---------------------------------------------------------------------------
# Access
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class CoverRequest(BaseModel):
    photo_id: uuid.UUID


class PlaceRequest(BaseModel):
    text: str = Field(min_length=2, max_length=200)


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
# Shared pieces
# ---------------------------------------------------------------------------

def photo_json(row: dict) -> dict:
    return {
        "id": row["id"],
        "width": row["width"],
        "height": row["height"],
        "thumb_url": storage.url(row["thumb_key"]),
        "url": storage.url(row["file_key"]),
        "download_count": row["download_count"],
    }


def video_json(row: dict) -> dict:
    return {
        "id": row["id"],
        "width": row["width"],
        "height": row["height"],
        "seconds": row["seconds"],
        "poster_url": storage.url(row["poster_key"]),
        "url": storage.url(row["file_key"]),
        "download_count": row["download_count"],
    }


def album_videos(connection, trip_id: int) -> list[dict]:
    return connection.execute(
        f"""
        SELECT id, width, height, seconds, file_key, poster_key, download_count
        FROM {APP}.videos WHERE trip_id = %s ORDER BY position, created_at
        """,
        (trip_id,),
    ).fetchall()


def place_json(row: dict) -> dict | None:
    if row.get("lat") is None:
        return None
    return {
        "name": {"bg": row["name_bg"], "en": row["name_en"]},
        "country": {"bg": row["country_bg"], "en": row["country_en"]},
        "lat": row["lat"],
        "lng": row["lng"],
    }


def album_photos(connection, trip_id: int) -> list[dict]:
    return connection.execute(
        f"""
        SELECT id, width, height, file_key, thumb_key, download_count FROM {APP}.photos
        WHERE trip_id = %s ORDER BY position, created_at
        """,
        (trip_id,),
    ).fetchall()


def remember_place(connection, destination: str, found: dict, source: str) -> int:
    """Keep where a destination is; an existing answer is replaced."""
    return connection.execute(
        f"""
        INSERT INTO {APP}.places
            (lookup, name_bg, name_en, country_bg, country_en, lat, lng, source)
        VALUES (%(lookup)s, %(name_bg)s, %(name_en)s, %(country_bg)s, %(country_en)s,
                %(lat)s, %(lng)s, %(source)s)
        ON CONFLICT (lookup) DO UPDATE SET
            name_bg = EXCLUDED.name_bg, name_en = EXCLUDED.name_en,
            country_bg = EXCLUDED.country_bg, country_en = EXCLUDED.country_en,
            lat = EXCLUDED.lat, lng = EXCLUDED.lng, source = EXCLUDED.source
        RETURNING id
        """,
        {**found, "lookup": places.lookup_key(destination), "source": source},
    ).fetchone()["id"]


def place_for(connection, destination: str) -> int | None:
    """The remembered place of a destination, searched once if new."""
    known = connection.execute(
        f"SELECT id FROM {APP}.places WHERE lookup = %s", (places.lookup_key(destination),)
    ).fetchone()
    if known:
        return known["id"]
    found = places.find(destination)
    return remember_place(connection, destination, found, "auto") if found else None


def finished_trip(connection, trip_id: int) -> dict:
    trip = connection.execute(
        f"SELECT id, destination, departure_date, return_date FROM {SRC}.trips WHERE id = %s",
        (trip_id,),
    ).fetchone()
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    if not trips.is_over(trip):
        raise HTTPException(status_code=409, detail="The trip is not over yet")
    return trip


def album_or_404(connection, trip_id: int) -> dict:
    album = connection.execute(
        f"""
        SELECT a.*, t.destination, t.departure_date, t.return_date
        FROM {APP}.albums a JOIN {SRC}.trips t ON t.id = a.trip_id
        WHERE a.trip_id = %s
        """,
        (trip_id,),
    ).fetchone()
    if album is None:
        raise HTTPException(status_code=404, detail="Open the album first")
    return album


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

def album_state(row: dict) -> str:
    """'empty' (no photos or videos yet), 'draft' or 'published'."""
    if row["status"] == "published":
        return "published"
    return "draft" if row["photo_count"] or row["video_count"] else "empty"


@app.get("/admin/trips", dependencies=[Depends(require_admin)])
def admin_trips():
    """Finished trips from the Management System, newest first, with the state
    of their album. Trips still on the road or in the future are left out."""
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT t.id, t.destination, t.departure_date, t.return_date,
                   a.slug, coalesce(a.status, 'draft') AS status,
                   coalesce(c.thumb_key, (SELECT v.poster_key FROM {APP}.videos v WHERE v.trip_id = t.id
                                          ORDER BY v.position, v.created_at LIMIT 1)) AS cover_thumb_key,
                   (SELECT count(*) FROM {APP}.photos p WHERE p.trip_id = t.id) AS photo_count,
                   (SELECT count(*) FROM {APP}.videos v WHERE v.trip_id = t.id) AS video_count
            FROM {SRC}.trips t
            LEFT JOIN {APP}.albums a ON a.trip_id = t.id
            LEFT JOIN {APP}.photos c ON c.id = a.cover_photo_id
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
            "cover_thumb_url": storage.url(row["cover_thumb_key"]) if row["cover_thumb_key"] else None,
        })
    result.sort(key=lambda r: (r["departure_date"] or FIRST_DAY, r["trip_id"]), reverse=True)
    return result


@app.post("/admin/trips/{trip_id}/album", dependencies=[Depends(require_admin)])
def open_album(trip_id: int):
    """Start (or return) the album of a finished trip. It stays a draft.
    The destination is placed on the map by itself when it can be."""
    with get_connection() as connection:
        trip = finished_trip(connection, trip_id)
        existing = connection.execute(
            f"SELECT 1 FROM {APP}.albums WHERE trip_id = %s", (trip_id,)
        ).fetchone()
        if not existing:
            base = trips.make_slug(trip["destination"], trip["departure_date"])
            slug, n = base, 1
            while connection.execute(
                f"SELECT 1 FROM {APP}.albums WHERE slug = %s", (slug,)
            ).fetchone():
                n += 1
                slug = f"{base}-{n}"
            # Two taps at once (or a phone retrying) must not fail: the second
            # one simply finds the album the first one made
            connection.execute(
                f"""
                INSERT INTO {APP}.albums (trip_id, slug, place_id) VALUES (%s, %s, %s)
                ON CONFLICT (trip_id) DO NOTHING
                """,
                (trip_id, slug, place_for(connection, trip["destination"])),
            )
    return admin_album(trip_id)


@app.get("/admin/trips/{trip_id}", dependencies=[Depends(require_admin)])
def admin_album(trip_id: int):
    with get_connection() as connection:
        album = album_or_404(connection, trip_id)
        place = connection.execute(
            f"SELECT * FROM {APP}.places WHERE id = %s", (album["place_id"],)
        ).fetchone() if album["place_id"] else None
        rows = album_photos(connection, trip_id)
        clips = album_videos(connection, trip_id)
    return {
        "trip_id": trip_id,
        "destination": album["destination"],
        "departure_date": trips.parse_day(album["departure_date"]),
        "return_date": trips.parse_day(album["return_date"]),
        "slug": album["slug"],
        "status": album["status"],
        "place": place_json(place) if place else None,
        "needs_place": place is None,
        "cover_photo_id": album["cover_photo_id"],
        "photos": [photo_json(row) for row in rows],
        "videos": [video_json(row) for row in clips],
        "stats": {
            "views": album["view_count"],
            "shares": album["share_count"],
            "downloads": sum(row["download_count"] for row in rows + clips),
        },
    }


@app.post("/admin/trips/{trip_id}/photos", dependencies=[Depends(require_admin)])
def upload_photo(trip_id: int, file: UploadFile = File(...)):
    """One photo per request, so a phone can show progress and retry one."""
    data = file.file.read(photo_files.MAX_UPLOAD_BYTES + 1)
    with get_connection() as connection:
        album = album_or_404(connection, trip_id)
    try:
        made = photo_files.process(data)
    except photo_files.NotAPhoto as error:
        raise HTTPException(status_code=422, detail=str(error))

    photo_id = uuid.uuid4()
    file_key = f"{album['slug']}/{photo_id}.jpg"
    thumb_key = f"{album['slug']}/{photo_id}-t.jpg"
    storage.put(file_key, made["full"])
    storage.put(thumb_key, made["thumb"])
    try:
        with get_connection() as connection:
            row = connection.execute(
                f"""
                INSERT INTO {APP}.photos (id, trip_id, position, file_key, thumb_key, width, height, bytes)
                VALUES (%s, %s,
                        (SELECT coalesce(max(position) + 1, 0) FROM {APP}.photos WHERE trip_id = %s),
                        %s, %s, %s, %s, %s)
                RETURNING id, width, height, file_key, thumb_key, download_count
                """,
                (photo_id, trip_id, trip_id, file_key, thumb_key,
                 made["width"], made["height"], len(made["full"])),
            ).fetchone()
            connection.execute(
                f"UPDATE {APP}.albums SET cover_photo_id = %s "
                f"WHERE trip_id = %s AND cover_photo_id IS NULL",
                (photo_id, trip_id),
            )
    except Exception:
        storage.delete(file_key)
        storage.delete(thumb_key)
        raise
    return photo_json(row)


@app.post("/admin/trips/{trip_id}/videos", dependencies=[Depends(require_admin)])
def upload_video(trip_id: int, file: UploadFile = File(...)):
    """One video per request. It goes to disk, never all into memory, is
    re-packed without its metadata (see videos.py) and gets a poster."""
    with get_connection() as connection:
        album = album_or_404(connection, trip_id)

    with tempfile.TemporaryDirectory(prefix="gallery-video-") as folder:
        source, clip = Path(folder) / "upload", Path(folder) / "clip.mp4"
        with source.open("wb") as target:
            copied = 0
            while chunk := file.file.read(1024 * 1024):
                copied += len(chunk)
                if copied > video_files.MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="The video is too big")
                target.write(chunk)
        try:
            info = video_files.prepare(source, clip)
            still = video_files.poster(clip, info["seconds"])
        except video_files.NotAVideo as error:
            raise HTTPException(status_code=422, detail=str(error))

        video_id = uuid.uuid4()
        file_key = f"{album['slug']}/{video_id}.mp4"
        poster_key = f"{album['slug']}/{video_id}-p.jpg"
        size = clip.stat().st_size
        storage.put_file(file_key, clip)
    storage.put(poster_key, still)
    try:
        with get_connection() as connection:
            row = connection.execute(
                f"""
                INSERT INTO {APP}.videos
                    (id, trip_id, position, file_key, poster_key, width, height, seconds, bytes)
                VALUES (%s, %s,
                        (SELECT coalesce(max(position) + 1, 0) FROM {APP}.videos WHERE trip_id = %s),
                        %s, %s, %s, %s, %s, %s)
                RETURNING id, width, height, seconds, file_key, poster_key, download_count
                """,
                (video_id, trip_id, trip_id, file_key, poster_key,
                 info["width"], info["height"], info["seconds"], size),
            ).fetchone()
    except Exception:
        storage.delete(file_key)
        storage.delete(poster_key)
        raise
    return video_json(row)


@app.delete("/admin/videos/{video_id}", dependencies=[Depends(require_admin)])
def delete_video(video_id: uuid.UUID):
    """Gone at once, also from a published album."""
    with get_connection() as connection:
        row = connection.execute(
            f"DELETE FROM {APP}.videos WHERE id = %s RETURNING file_key, poster_key",
            (video_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Video not found")
    storage.delete(row["file_key"])
    storage.delete(row["poster_key"])
    return {"deleted": str(video_id)}


@app.delete("/admin/photos/{photo_id}", dependencies=[Depends(require_admin)])
def delete_photo(photo_id: uuid.UUID):
    """Gone at once, also from a published album (a person may ask for it)."""
    with get_connection() as connection:
        row = connection.execute(
            f"DELETE FROM {APP}.photos WHERE id = %s RETURNING trip_id, file_key, thumb_key",
            (photo_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Photo not found")
        # If it was the cover, the first remaining photo becomes the cover
        connection.execute(
            f"""
            UPDATE {APP}.albums SET cover_photo_id = (
                SELECT id FROM {APP}.photos WHERE trip_id = %(trip)s
                ORDER BY position, created_at LIMIT 1)
            WHERE trip_id = %(trip)s AND cover_photo_id IS NULL
            """,
            {"trip": row["trip_id"]},
        )
    storage.delete(row["file_key"])
    storage.delete(row["thumb_key"])
    return {"deleted": str(photo_id)}


@app.put("/admin/trips/{trip_id}/cover", dependencies=[Depends(require_admin)])
def set_cover(trip_id: int, body: CoverRequest):
    with get_connection() as connection:
        album_or_404(connection, trip_id)
        updated = connection.execute(
            f"""
            UPDATE {APP}.albums SET cover_photo_id = %s
            WHERE trip_id = %s
              AND EXISTS (SELECT 1 FROM {APP}.photos WHERE id = %s AND trip_id = %s)
            RETURNING trip_id
            """,
            (body.photo_id, trip_id, body.photo_id, trip_id),
        ).fetchone()
    if updated is None:
        raise HTTPException(status_code=404, detail="That photo is not in this album")
    return {"cover_photo_id": body.photo_id}


@app.put("/admin/trips/{trip_id}/place", dependencies=[Depends(require_admin)])
def set_place(trip_id: int, body: PlaceRequest):
    """The admin's answer to "Къде е това?". It is remembered for every
    trip with the same destination."""
    found = places.find_any(body.text)
    if found is None:
        raise HTTPException(status_code=422, detail="No place with that name was found")
    with get_connection() as connection:
        album = album_or_404(connection, trip_id)
        place_id = remember_place(connection, album["destination"], found, "admin")
        connection.execute(
            f"UPDATE {APP}.albums SET place_id = %s WHERE trip_id = %s", (place_id, trip_id)
        )
    return {"place": place_json(found)}


@app.post("/admin/trips/{trip_id}/publish", dependencies=[Depends(require_admin)])
def publish(trip_id: int):
    with get_connection() as connection:
        album = album_or_404(connection, trip_id)
        if album["place_id"] is None:
            raise HTTPException(status_code=409, detail="The album needs a place on the map")
        # A photo or a video is enough (a trip may have only its video)
        if not connection.execute(
            f"SELECT 1 FROM {APP}.photos WHERE trip_id = %(t)s "
            f"UNION ALL SELECT 1 FROM {APP}.videos WHERE trip_id = %(t)s LIMIT 1", {"t": trip_id}
        ).fetchone():
            raise HTTPException(status_code=409, detail="The album has no photos or videos")
        connection.execute(
            f"""
            UPDATE {APP}.albums SET status = 'published',
                   published_at = coalesce(published_at, %s)
            WHERE trip_id = %s
            """,
            (datetime.now(timezone.utc), trip_id),
        )
    return {"status": "published", "slug": album["slug"]}


@app.post("/admin/trips/{trip_id}/unpublish", dependencies=[Depends(require_admin)])
def unpublish(trip_id: int):
    with get_connection() as connection:
        album_or_404(connection, trip_id)
        connection.execute(
            f"UPDATE {APP}.albums SET status = 'draft' WHERE trip_id = %s", (trip_id,)
        )
    return {"status": "draft"}


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------

PUBLIC_ALBUM = f"""
    SELECT a.trip_id, a.slug, t.destination, t.departure_date, t.return_date,
           a.subtitle_bg, a.subtitle_en, a.published_at,
           pl.name_bg, pl.name_en, pl.country_bg, pl.country_en, pl.lat, pl.lng,
           c.thumb_key AS cover_thumb_key, c.file_key AS cover_file_key,
           (SELECT v.poster_key FROM {APP}.videos v WHERE v.trip_id = a.trip_id
             ORDER BY v.position, v.created_at LIMIT 1) AS first_poster_key,
           (SELECT count(*) FROM {APP}.photos p WHERE p.trip_id = a.trip_id) AS photo_count,
           (SELECT count(*) FROM {APP}.videos v WHERE v.trip_id = a.trip_id) AS video_count
    FROM {APP}.albums a
    JOIN {SRC}.trips t ON t.id = a.trip_id
    LEFT JOIN {APP}.places pl ON pl.id = a.place_id
    LEFT JOIN {APP}.photos c ON c.id = a.cover_photo_id
    WHERE a.status = 'published'
"""


def album_cover(row: dict) -> dict | None:
    """The chosen photo, or the first video's still when there are no photos."""
    if row["cover_file_key"] is not None:
        return {"thumb_url": storage.url(row["cover_thumb_key"]), "url": storage.url(row["cover_file_key"])}
    if row["first_poster_key"] is not None:
        poster = storage.url(row["first_poster_key"])
        return {"thumb_url": poster, "url": poster}
    return None


def public_album(row: dict) -> dict:
    return {
        "slug": row["slug"],
        "destination": row["destination"],
        "departure_date": trips.parse_day(row["departure_date"]),
        "return_date": trips.parse_day(row["return_date"]),
        "subtitle": {"bg": row["subtitle_bg"], "en": row["subtitle_en"]},
        "place": place_json(row),
        "cover": album_cover(row),
        "photo_count": row["photo_count"],
        "video_count": row["video_count"],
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
        rows = album_photos(connection, row["trip_id"])
        clips = album_videos(connection, row["trip_id"])
    return {**public_album(row), "photos": [photo_json(r) for r in rows],
            "videos": [video_json(r) for r in clips]}


@app.post("/public/albums/{slug}/{counter}")
def count_album(slug: str, counter: str):
    """Somebody opened the album ('view') or pressed share ('share')."""
    column = {"view": "view_count", "share": "share_count"}.get(counter)
    if column is None:
        raise HTTPException(status_code=404, detail="Not found")
    with get_connection() as connection:
        done = connection.execute(
            f"UPDATE {APP}.albums SET {column} = {column} + 1 "
            f"WHERE slug = %s AND status = 'published' RETURNING 1",
            (slug,),
        ).fetchone()
    if done is None:
        raise HTTPException(status_code=404, detail="Album not found")
    return {"ok": True}


@app.get("/public/photos/{photo_id}/download")
def download_photo(photo_id: uuid.UUID):
    """The photo as a file named after the trip, counted as one download."""
    with get_connection() as connection:
        row = connection.execute(
            f"""
            UPDATE {APP}.photos p SET download_count = download_count + 1
            FROM {APP}.albums a
            WHERE p.id = %s AND a.trip_id = p.trip_id AND a.status = 'published'
            RETURNING p.file_key, a.slug,
                (SELECT count(*) FROM {APP}.photos q
                 WHERE q.trip_id = p.trip_id
                   AND (q.position, q.created_at) < (p.position, p.created_at)) AS place_in_album
            """,
            (photo_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    name = f"enev-{row['slug']}-{row['place_in_album'] + 1:03}.jpg"
    source = storage.open(row["file_key"])
    if source is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    return StreamingResponse(
        _read_chunks(source), media_type="image/jpeg",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@app.get("/public/videos/{video_id}/download")
def download_video(video_id: uuid.UUID):
    """The video as a file named after the trip, counted as one download."""
    with get_connection() as connection:
        row = connection.execute(
            f"""
            UPDATE {APP}.videos v SET download_count = download_count + 1
            FROM {APP}.albums a
            WHERE v.id = %s AND a.trip_id = v.trip_id AND a.status = 'published'
            RETURNING v.file_key, v.bytes, a.slug,
                (SELECT count(*) FROM {APP}.videos w
                 WHERE w.trip_id = v.trip_id
                   AND (w.position, w.created_at) < (v.position, v.created_at)) AS place_in_album
            """,
            (video_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Video not found")
    number = "" if row["place_in_album"] == 0 else f"-{row['place_in_album'] + 1}"
    source = storage.open(row["file_key"])
    if source is None:
        raise HTTPException(status_code=404, detail="Video not found")
    return StreamingResponse(
        _read_chunks(source), media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="enev-{row["slug"]}-video{number}.mp4"',
                 "Content-Length": str(row["bytes"])},
    )


def _read_chunks(source):
    with source:
        while chunk := source.read(256 * 1024):
            yield chunk


class _Chunks:
    """A write-only file for ZipFile that hands out what was written."""

    def __init__(self):
        self.parts: list[bytes] = []

    def write(self, data: bytes) -> int:
        self.parts.append(bytes(data))
        return len(data)

    def flush(self) -> None:
        pass

    def take(self) -> bytes:
        data, self.parts = b"".join(self.parts), []
        return data


@app.get("/public/albums/{slug}/zip")
def download_album(slug: str):
    """Every photo of the album in one ZIP, sent while it is being made, so
    neither the server nor the phone has to hold it all. Each photo in it
    counts as one download."""
    with get_connection() as connection:
        album = connection.execute(
            f"SELECT trip_id FROM {APP}.albums WHERE slug = %s AND status = 'published'", (slug,)
        ).fetchone()
        if album is None:
            raise HTTPException(status_code=404, detail="Album not found")
        rows = connection.execute(
            f"""
            UPDATE {APP}.photos SET download_count = download_count + 1
            WHERE trip_id = %s RETURNING file_key, position, created_at
            """,
            (album["trip_id"],),
        ).fetchall()
    rows.sort(key=lambda r: (r["position"], r["created_at"]))
    keys = [r["file_key"] for r in rows]

    def stream():
        out = _Chunks()
        # Photos are JPEG already; packing them again would only cost time
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
            for number, key in enumerate(keys, start=1):
                source = storage.open(key)
                if source is None:
                    continue
                with source, archive.open(f"enev-{slug}-{number:03}.jpg", "w") as target:
                    while chunk := source.read(256 * 1024):
                        target.write(chunk)
                        yield out.take()
        yield out.take()

    return StreamingResponse(
        stream(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="enev-{slug}.zip"'},
    )


@app.get("/public/albums/{slug}/og.jpg")
def share_picture(slug: str):
    """The picture Facebook and Viber show for the album's link."""
    with get_connection() as connection:
        # The cover photo (or the first photo); with no photos, the first
        # video's still
        row = connection.execute(
            f"""
            SELECT pick.id, pick.file_key FROM {APP}.albums a
            CROSS JOIN LATERAL (
                (SELECT c.id, c.file_key, 0 AS rank, 0 AS position, c.created_at FROM {APP}.photos c
                 WHERE c.id = a.cover_photo_id)
                UNION ALL
                (SELECT p.id, p.file_key, 1, p.position, p.created_at FROM {APP}.photos p
                 WHERE p.trip_id = a.trip_id)
                UNION ALL
                (SELECT v.id, v.poster_key, 2, v.position, v.created_at FROM {APP}.videos v
                 WHERE v.trip_id = a.trip_id)
                ORDER BY rank, position, created_at LIMIT 1
            ) AS pick
            WHERE a.slug = %s AND a.status = 'published'
            """,
            (slug,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Album not found")
    key = f"og/{slug}-{str(row['id'])[:8]}.jpg"
    if storage.exists(key):
        picture = storage.read(key)
    else:
        picture = photo_files.share_image(storage.read(row["file_key"]))
        storage.put(key, picture)
    return Response(picture, media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"})
