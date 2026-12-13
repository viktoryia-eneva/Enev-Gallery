"""The live site: the built web app and the API on one address.

    uvicorn server:site

  /api/...      the API (main.py)
  /assets/...   the built web app's files (cached for a year)
  everything else  the web app's index.html, with the title, description
                   and picture written into it for Facebook and Viber,
                   which read the page without running its JavaScript.

Settings: GALLERY_PUBLIC_URL (the site's own address, e.g.
https://spomeni.enevgroup.com) and GALLERY_DIST_DIR (frontend/dist).
"""
import html
import re
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse

import main as api
import trips
import videos
from config import setting
from database import APP, SRC, get_connection

DIST = Path(setting("GALLERY_DIST_DIR") or Path(__file__).resolve().parent.parent / "frontend" / "dist")
PUBLIC_URL = setting("GALLERY_PUBLIC_URL", "http://localhost:8000").rstrip("/")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
MONTHS = ["януари", "февруари", "март", "април", "май", "юни", "юли",
          "август", "септември", "октомври", "ноември", "декември"]

BRAND = "Спомени от пътя"
COMPANY = "Enev Group Holiday"
HOME_TEXT = "Снимки от екскурзиите на Enev Group Holiday. Намери своята на картата и изтегли снимките."

LIVE_SETTINGS = ("GALLERY_PUBLIC_URL", "GALLERY_DATABASE_URL", "GALLERY_ADMIN_EMAIL",
                 "GALLERY_PASSWORD_HASH", "GALLERY_SECRET_KEY", "GALLERY_R2_BUCKET")


def check_live() -> None:
    """On the live site (GALLERY_LIVE=1) a missing setting stops the start,
    instead of a half-working site: photos in a local folder would vanish on
    the next deploy, and a localhost address would break every shared link."""
    if setting("GALLERY_LIVE") != "1":
        return
    missing = [name for name in LIVE_SETTINGS if not setting(name)]
    if missing:
        raise RuntimeError(f"Live site, but these settings are missing: {', '.join(missing)}")
    if not PUBLIC_URL.startswith("https://"):
        raise RuntimeError("Live site, but GALLERY_PUBLIC_URL is not an https address")
    if api.storage.local:
        raise RuntimeError("Live site, but photos would go to a local folder (set the R2 settings)")
    if not (DIST / "index.html").is_file():
        raise RuntimeError(f"Live site, but the built web app is missing: {DIST}")
    for tool in ("ffmpeg", "ffprobe"):
        videos._tool(tool)  # videos cannot be taken without them


check_live()
site = FastAPI(title="ENEV Gallery site", docs_url=None, redoc_url=None, openapi_url=None)
site.mount("/api", api.app)


def bg_dates(first: str | None, last: str | None) -> str:
    """'14–16 ноември 2026', '21 ноември 2026', '30 октомври – 2 ноември 2026'."""
    a, b = trips.parse_day(first), trips.parse_day(last)
    if a is None:
        return ""
    if b is None or b == a:
        return f"{a.day} {MONTHS[a.month - 1]} {a.year}"
    if (a.month, a.year) == (b.month, b.year):
        return f"{a.day}–{b.day} {MONTHS[b.month - 1]} {b.year}"
    return f"{a.day} {MONTHS[a.month - 1]} – {b.day} {MONTHS[b.month - 1]} {b.year}"


def photos_word(n: int) -> str:
    return "1 снимка" if n == 1 else f"{n} снимки"


def contents(photos: int, videos: int) -> str:
    """"8 снимки и видео", "8 снимки", "Видео" """
    if not videos:
        return photos_word(photos)
    if not photos:
        return "Видео"
    return f"{photos_word(photos)} и видео"


def album_meta(slug: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            f"""
            SELECT t.destination, t.departure_date, t.return_date,
                   (SELECT count(*) FROM {APP}.photos p WHERE p.trip_id = a.trip_id) AS photo_count,
                   (SELECT count(*) FROM {APP}.videos v WHERE v.trip_id = a.trip_id) AS video_count
            FROM {APP}.albums a JOIN {SRC}.trips t ON t.id = a.trip_id
            WHERE a.slug = %s AND a.status = 'published'
            """,
            (slug,),
        ).fetchone()
    if row is None:
        return None
    when = bg_dates(row["departure_date"], row["return_date"])
    return {
        "title": f"{row['destination']} · {BRAND}",
        "description": f"{when} · {contents(row['photo_count'], row['video_count'])} от екскурзията с {COMPANY}. Разгледай и изтегли своите.",
        "image": f"{PUBLIC_URL}/api/public/albums/{slug}/og.jpg",
        "url": f"{PUBLIC_URL}/{slug}",
    }


def page(meta: dict, status: int = 200, robots: str | None = None, app: bool = False) -> HTMLResponse:
    index = (DIST / "index.html").read_text(encoding="utf-8")
    e = lambda text: html.escape(text, quote=True)  # noqa: E731
    tags = [
        f'<meta name="description" content="{e(meta["description"])}" />',
        '<meta property="og:type" content="website" />',
        f'<meta property="og:site_name" content="{e(BRAND)} · {e(COMPANY)}" />',
        f'<meta property="og:title" content="{e(meta["title"])}" />',
        f'<meta property="og:description" content="{e(meta["description"])}" />',
        f'<meta property="og:url" content="{e(meta["url"])}" />',
        f'<meta property="og:image" content="{e(meta["image"])}" />',
        '<meta property="og:image:width" content="1200" />',
        '<meta property="og:image:height" content="630" />',
        '<meta property="og:locale" content="bg_BG" />',
        '<meta property="og:locale:alternate" content="en_GB" />',
        '<meta name="twitter:card" content="summary_large_image" />',
        f'<link rel="canonical" href="{e(meta["url"])}" />',
    ]
    if robots:
        tags.append(f'<meta name="robots" content="{robots}" />')
    if app:
        # The admin can be put on the phone's home screen as an app. Only
        # admin pages link the manifest, so visitors are never offered it.
        tags += [
            '<link rel="manifest" href="/admin.webmanifest" />',
            '<meta name="apple-mobile-web-app-capable" content="yes" />',
            '<meta name="apple-mobile-web-app-title" content="Enev Gallery" />',
        ]
        index = re.sub(r'<link rel="apple-touch-icon"[^>]*>', '<link rel="apple-touch-icon" href="/apple-touch-icon.png" />', index)
    # The built page has its own title and description: replace them
    index = re.sub(r"<title>.*?</title>", f"<title>{e(meta['title'])}</title>", index, flags=re.S)
    index = re.sub(r'\s*<meta name="description"[^>]*>', "", index)
    index = index.replace("</head>", "    " + "\n    ".join(tags) + "\n  </head>", 1)
    return HTMLResponse(index, status_code=status, headers={"Cache-Control": "no-cache"})


HOME = {
    "title": f"{BRAND} · {COMPANY}",
    "description": HOME_TEXT,
    "image": f"{PUBLIC_URL}/og-default.jpg",
    "url": f"{PUBLIC_URL}/",
}


@site.get("/{path:path}")
def web(path: str):
    # A real file of the built app (scripts, styles, fonts, icons)
    if path and ".." not in path:
        file = DIST / path
        if file.is_file():
            immutable = path.startswith("assets/")
            kind = "application/manifest+json" if file.suffix == ".webmanifest" else None
            return FileResponse(file, media_type=kind, headers={
                "Cache-Control": "public, max-age=31536000, immutable" if immutable else "public, max-age=3600",
            })

    if path in ("", "/"):
        return page(HOME)
    if path == "admin" or path.startswith("admin/"):
        return page({**HOME, "title": f"Админ · {BRAND}"}, robots="noindex, nofollow", app=True)
    slug = path.strip("/")
    meta = album_meta(slug) if SLUG.match(slug) else None
    if meta is None:
        return page({**HOME, "url": f"{PUBLIC_URL}/{slug}"}, status=404, robots="noindex")
    return page(meta)
