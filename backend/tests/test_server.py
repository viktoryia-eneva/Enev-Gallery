"""The live site: the web app's page with Facebook tags, its files, and the
API under /api."""
import os
import tempfile
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from test_album_flow import jpeg, upload

DIST = Path(tempfile.mkdtemp(prefix="gallery-pytest-dist-"))
(DIST / "assets").mkdir()
(DIST / "index.html").write_text(
    '<!doctype html><html lang="bg"><head><title>Спомени от пътя</title>'
    '<meta name="description" content="old" /></head><body><div id="root"></div></body></html>',
    encoding="utf-8",
)
(DIST / "assets" / "app-123.js").write_text("console.log(1)", encoding="utf-8")
(DIST / "og-default.jpg").write_bytes(b"jpeg")


@pytest.fixture()
def site(client):
    os.environ["GALLERY_DIST_DIR"] = str(DIST)
    os.environ["GALLERY_PUBLIC_URL"] = "https://spomeni.example.test"
    import server
    from fastapi.testclient import TestClient

    assert server.DIST == DIST
    return TestClient(server.site)


def test_the_map_page_has_its_own_facebook_tags(site):
    page = site.get("/")
    assert page.status_code == 200
    assert '<meta property="og:title" content="Спомени от пътя · Enev Group Holiday" />' in page.text
    assert 'content="https://spomeni.example.test/og-default.jpg"' in page.text
    assert 'content="old"' not in page.text and page.text.count('name="description"') == 1


def test_an_album_link_shows_its_trip_dates_and_cover_on_facebook(site, client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    upload(client, admin, data=jpeg(size=(2400, 1600)))
    client.post("/admin/trips/1/publish", headers=admin)

    page = site.get("/krayova-2026-11-14")
    assert page.status_code == 200
    assert "<title>Крайова · Спомени от пътя</title>" in page.text
    assert "14–16 ноември 2026 · 1 снимка" in page.text
    image_url = "https://spomeni.example.test/api/public/albums/krayova-2026-11-14/og.jpg"
    assert f'<meta property="og:image" content="{image_url}" />' in page.text

    picture = site.get("/api/public/albums/krayova-2026-11-14/og.jpg")
    assert picture.status_code == 200
    assert Image.open(BytesIO(picture.content)).size == (1200, 630)


def test_unknown_or_unpublished_albums_are_404_but_still_open_the_app(site, client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    for path in ("/krayova-2026-11-14", "/no-such-trip", "/Not-A-Slug"):
        page = site.get(path)
        assert page.status_code == 404
        assert '<div id="root">' in page.text
        assert 'name="robots" content="noindex"' in page.text


def test_the_admin_page_is_never_indexed(site):
    page = site.get("/admin/trip/1")
    assert page.status_code == 200
    assert 'content="noindex, nofollow"' in page.text


def test_built_files_are_served_and_cached(site):
    script = site.get("/assets/app-123.js")
    assert script.status_code == 200 and "immutable" in script.headers["cache-control"]
    assert site.get("/../index.html").status_code in (200, 404)


def test_the_api_lives_under_api(site):
    assert site.get("/api/health").json() == {"ok": True}
    assert site.get("/api/public/albums").json() == []


@pytest.mark.parametrize("first, last, text", [
    ("2026-11-14", "2026-11-16", "14–16 ноември 2026"),
    ("2026-11-21", None, "21 ноември 2026"),
    ("2026-10-30", "2026-11-02", "30 октомври – 2 ноември 2026"),
])
def test_dates_read_naturally_in_bulgarian(site, first, last, text):
    import server
    assert server.bg_dates(first, last) == text


def test_the_live_site_refuses_to_start_half_set_up(site, monkeypatch):
    import server
    monkeypatch.delenv("GALLERY_LIVE", raising=False)
    server.check_live()  # building and the demo: no checks
    monkeypatch.setenv("GALLERY_LIVE", "1")
    for name in server.LIVE_SETTINGS:
        monkeypatch.setenv(name, "x")
    # Photos still in a local folder: refused
    with pytest.raises(RuntimeError, match="local folder"):
        server.check_live()
    monkeypatch.delenv("GALLERY_PASSWORD_HASH")
    with pytest.raises(RuntimeError, match="GALLERY_PASSWORD_HASH"):
        server.check_live()


def test_only_the_admin_can_be_installed_as_a_phone_app(site):
    (DIST / "admin.webmanifest").write_text('{"id": "/admin"}', encoding="utf-8")
    assert 'rel="manifest"' in site.get("/admin").text
    assert 'rel="manifest"' not in site.get("/").text
    manifest = site.get("/admin.webmanifest")
    assert manifest.headers["content-type"].startswith("application/manifest+json")
