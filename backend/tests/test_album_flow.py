"""The admin's whole path: open an album, upload, pick a cover, place it on
the map, publish, and what the public then sees and downloads."""
from io import BytesIO

from PIL import Image


def jpeg(color=(40, 120, 200), size=(1600, 1200)):
    out = BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


def upload(client, admin, trip_id=1, data=None, name="photo.jpg"):
    return client.post(
        f"/admin/trips/{trip_id}/photos",
        headers=admin,
        files={"file": (name, data if data is not None else jpeg(), "image/jpeg")},
    )


def media(client, url):
    response = client.get(url)
    assert response.status_code == 200
    return Image.open(BytesIO(response.content))


def test_opening_an_album_finds_the_place_by_itself(client, admin):
    album = client.post("/admin/trips/1/album", headers=admin).json()
    assert album["slug"] == "krayova-2026-11-14"
    assert album["needs_place"] is False
    assert album["place"]["name"] == {"bg": "Крайова", "en": "Craiova"}
    assert album["place"]["country"] == {"bg": "Румъния", "en": "Romania"}


def test_the_same_destination_is_searched_only_once(client, admin, db, fake_map_search):
    client.post("/admin/trips/1/album", headers=admin)
    db.execute("UPDATE gallery_pytest_src.trips SET destination = 'Крайова' WHERE id = 2")
    client.post("/admin/trips/2/album", headers=admin)
    assert fake_map_search.count("Крайова") == 1


def test_an_unknown_place_is_asked_once_and_remembered(client, admin):
    album = client.post("/admin/trips/2/album", headers=admin).json()
    assert album["needs_place"] is True

    assert client.put("/admin/trips/2/place", headers=admin, json={"text": "Нищо такова"}).status_code == 422
    answer = client.put("/admin/trips/2/place", headers=admin, json={"text": "Рилски манастир"})
    assert answer.status_code == 200
    again = client.get("/admin/trips/2", headers=admin).json()
    assert again["needs_place"] is False
    assert again["place"]["name"]["en"] == "Rila Monastery"


def test_an_upload_gets_the_logo_and_becomes_the_cover(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    photo = upload(client, admin, data=jpeg(color=(255, 255, 255))).json()

    assert (photo["width"], photo["height"]) == (1600, 1200)
    full = media(client, photo["url"]).convert("RGB")
    assert min(full.getpixel((1600 - 120, 1200 - 120))) < 230, "logo bottom-right"
    assert min(full.getpixel((20, 20))) > 240
    assert max(media(client, photo["thumb_url"]).size) == 800

    album = client.get("/admin/trips/1", headers=admin).json()
    assert album["cover_photo_id"] == photo["id"]
    assert [p["id"] for p in album["photos"]] == [photo["id"]]


def test_uploads_need_an_open_album_and_a_real_photo(client, admin):
    assert upload(client, admin).status_code == 404
    client.post("/admin/trips/1/album", headers=admin)
    refused = upload(client, admin, data=b"not a photo", name="notes.txt")
    assert refused.status_code == 422
    assert client.post("/admin/trips/1/photos", files={"file": ("a.jpg", jpeg(), "image/jpeg")}).status_code == 401


def test_photos_keep_their_upload_order(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    ids = [upload(client, admin, data=jpeg(color=(i * 40, 50, 50))).json()["id"] for i in range(3)]
    album = client.get("/admin/trips/1", headers=admin).json()
    assert [p["id"] for p in album["photos"]] == ids


def test_the_cover_can_be_changed_but_only_to_a_photo_of_the_album(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    client.post("/admin/trips/2/album", headers=admin)
    first = upload(client, admin).json()["id"]
    second = upload(client, admin).json()["id"]
    elsewhere = upload(client, admin, trip_id=2).json()["id"]

    assert client.put("/admin/trips/1/cover", headers=admin, json={"photo_id": second}).status_code == 200
    assert client.get("/admin/trips/1", headers=admin).json()["cover_photo_id"] == second
    assert client.put("/admin/trips/1/cover", headers=admin, json={"photo_id": elsewhere}).status_code == 404
    assert first != second


def test_deleting_a_photo_removes_its_files_and_moves_the_cover(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    first = upload(client, admin).json()
    second = upload(client, admin).json()

    assert client.delete(f"/admin/photos/{first['id']}", headers=admin).status_code == 200
    assert client.get(first["url"]).status_code == 404
    assert client.get(first["thumb_url"]).status_code == 404
    album = client.get("/admin/trips/1", headers=admin).json()
    assert album["cover_photo_id"] == second["id"]
    assert client.delete(f"/admin/photos/{first['id']}", headers=admin).status_code == 404


def test_publishing_needs_photos_and_a_place(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    client.post("/admin/trips/2/album", headers=admin)
    assert client.post("/admin/trips/1/publish", headers=admin).status_code == 409  # no photos
    upload(client, admin, trip_id=2)
    assert client.post("/admin/trips/2/publish", headers=admin).status_code == 409  # no place
    upload(client, admin, trip_id=1)
    assert client.post("/admin/trips/1/publish", headers=admin).status_code == 200


def test_the_public_sees_only_published_albums_with_their_photos(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    photo = upload(client, admin).json()
    assert client.get("/public/albums").json() == []
    assert client.get("/public/albums/krayova-2026-11-14").status_code == 404
    assert client.get(f"/public/photos/{photo['id']}/download").status_code == 404

    client.post("/admin/trips/1/publish", headers=admin)
    albums = client.get("/public/albums").json()
    assert [a["slug"] for a in albums] == ["krayova-2026-11-14"]
    assert albums[0]["place"]["lat"] == 44.3302
    assert albums[0]["cover"]["thumb_url"] == photo["thumb_url"]
    page = client.get("/public/albums/krayova-2026-11-14").json()
    assert [p["id"] for p in page["photos"]] == [photo["id"]]

    states = {t["destination"]: t["state"] for t in client.get("/admin/trips", headers=admin).json()}
    assert states == {"Крайова": "published", "Одрин": "empty"}

    client.post("/admin/trips/1/unpublish", headers=admin)
    assert client.get("/public/albums").json() == []


def test_a_download_is_named_after_the_trip_and_counted(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    upload(client, admin)
    second = upload(client, admin).json()
    client.post("/admin/trips/1/publish", headers=admin)

    response = client.get(f"/public/photos/{second['id']}/download")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert 'filename="enev-krayova-2026-11-14-002.jpg"' in response.headers["content-disposition"]
    client.get(f"/public/photos/{second['id']}/download")

    album = client.get("/admin/trips/1", headers=admin).json()
    assert album["stats"]["downloads"] == 2
    assert [p["download_count"] for p in album["photos"]] == [0, 2]


def test_views_and_shares_are_counted_for_published_albums_only(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    upload(client, admin)
    assert client.post("/public/albums/krayova-2026-11-14/view").status_code == 404
    client.post("/admin/trips/1/publish", headers=admin)
    client.post("/public/albums/krayova-2026-11-14/view")
    client.post("/public/albums/krayova-2026-11-14/view")
    client.post("/public/albums/krayova-2026-11-14/share")
    assert client.post("/public/albums/krayova-2026-11-14/like").status_code == 404
    stats = client.get("/admin/trips/1", headers=admin).json()["stats"]
    assert stats == {"views": 2, "shares": 1, "downloads": 0}


def test_photo_files_are_cached_by_browsers(client, admin):
    client.post("/admin/trips/1/album", headers=admin)
    photo = upload(client, admin).json()
    assert "immutable" in client.get(photo["thumb_url"]).headers["cache-control"]


def test_opening_the_same_album_twice_at_once_does_not_fail(client, admin):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda _: client.post("/admin/trips/1/album", headers=admin), range(2)))
    assert [a.status_code for a in answers] == [200, 200]
    assert answers[0].json()["slug"] == answers[1].json()["slug"]


def test_all_photos_come_in_one_zip_named_after_the_trip(client, admin):
    import zipfile

    client.post("/admin/trips/1/album", headers=admin)
    first = upload(client, admin, data=jpeg(color=(10, 20, 30))).json()
    upload(client, admin, data=jpeg(color=(200, 20, 30)))
    assert client.get("/public/albums/krayova-2026-11-14/zip").status_code == 404
    client.post("/admin/trips/1/publish", headers=admin)

    response = client.get("/public/albums/krayova-2026-11-14/zip")
    assert response.status_code == 200
    assert 'filename="enev-krayova-2026-11-14.zip"' in response.headers["content-disposition"]
    archive = zipfile.ZipFile(BytesIO(response.content))
    assert archive.namelist() == ["enev-krayova-2026-11-14-001.jpg", "enev-krayova-2026-11-14-002.jpg"]
    assert archive.read("enev-krayova-2026-11-14-001.jpg") == client.get(first["url"]).content
    assert client.get("/admin/trips/1", headers=admin).json()["stats"]["downloads"] == 2
