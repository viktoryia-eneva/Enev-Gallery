"""Videos: uploaded as they are, re-packed without their location, shown in
the published album and on the map, downloaded and deleted in one tap."""
import shutil
import subprocess

import pytest

import videos
from test_album_flow import upload

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed")


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    """A 2 s upright clip with sound and a phone's location in it."""
    path = tmp_path_factory.mktemp("clips") / "trip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc=size=180x320:rate=25:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
        "-metadata", "location=+42.6977+023.3219/", "-metadata", "title=Secret",
        str(path),
    ], check=True)
    return path.read_bytes()


def send(client, admin, data, name="trip.mp4", trip_id=1):
    return client.post(f"/admin/trips/{trip_id}/videos", headers=admin,
                       files={"file": (name, data, "video/mp4")})


def test_a_video_is_kept_as_it_is_but_without_its_location(client, admin, clip, tmp_path):
    client.post("/admin/trips/1/album", headers=admin)
    video = send(client, admin, clip)
    assert video.status_code == 200, video.text
    video = video.json()
    assert (video["width"], video["height"]) == (180, 320)
    assert 1.5 < video["seconds"] < 2.5

    saved = client.get(video["url"])
    assert saved.status_code == 200 and saved.content[4:8] == b"ftyp"
    assert b"+42.6977" not in saved.content and b"Secret" not in saved.content
    # The index is at the front, so it plays while it loads
    assert saved.content.find(b"moov") < saved.content.find(b"mdat")
    still = tmp_path / "still.mp4"
    still.write_bytes(saved.content)
    assert videos.probe(still)["codec"] == "h264"

    poster = client.get(video["poster_url"])
    assert poster.status_code == 200 and poster.content[:2] == b"\xff\xd8"

    album = client.get("/admin/trips/1", headers=admin).json()
    assert [v["id"] for v in album["videos"]] == [video["id"]]


def test_only_real_short_videos_are_taken(client, admin, monkeypatch, clip):
    assert send(client, admin, clip).status_code == 404  # no album yet
    client.post("/admin/trips/1/album", headers=admin)
    assert send(client, admin, b"not a video", name="notes.txt").status_code == 422
    monkeypatch.setattr(videos, "MAX_SECONDS", 1)
    assert send(client, admin, clip).status_code == 422
    monkeypatch.setattr(videos, "MAX_UPLOAD_BYTES", 1000)
    assert send(client, admin, clip).status_code == 413
    assert client.post("/admin/trips/1/videos",
                       files={"file": ("a.mp4", clip, "video/mp4")}).status_code == 401


def test_the_public_sees_the_video_and_can_download_it(client, admin, clip):
    client.post("/admin/trips/1/album", headers=admin)
    upload(client, admin)
    video = send(client, admin, clip).json()
    client.post("/admin/trips/1/publish", headers=admin)

    on_map = client.get("/public/albums").json()[0]
    assert (on_map["photo_count"], on_map["video_count"]) == (1, 1)
    page = client.get("/public/albums/krayova-2026-11-14").json()
    assert [v["id"] for v in page["videos"]] == [video["id"]]

    file = client.get(f"/public/videos/{video['id']}/download")
    assert file.status_code == 200
    assert 'filename="enev-krayova-2026-11-14-video.mp4"' in file.headers["content-disposition"]
    assert file.content == client.get(video["url"]).content
    stats = client.get("/admin/trips/1", headers=admin).json()["stats"]
    assert stats["downloads"] == 1


def test_a_video_is_deleted_in_one_tap(client, admin, clip):
    client.post("/admin/trips/1/album", headers=admin)
    upload(client, admin)
    video = send(client, admin, clip).json()
    client.post("/admin/trips/1/publish", headers=admin)

    assert client.delete(f"/admin/videos/{video['id']}").status_code == 401
    assert client.delete(f"/admin/videos/{video['id']}", headers=admin).status_code == 200
    assert client.get(video["url"]).status_code == 404
    assert client.get(video["poster_url"]).status_code == 404
    assert client.get("/public/albums/krayova-2026-11-14").json()["videos"] == []
    assert client.get(f"/public/videos/{video['id']}/download").status_code == 404
    assert client.delete(f"/admin/videos/{video['id']}", headers=admin).status_code == 404


def test_a_draft_albums_video_cannot_be_downloaded(client, admin, clip):
    client.post("/admin/trips/1/album", headers=admin)
    video = send(client, admin, clip).json()
    assert client.get(f"/public/videos/{video['id']}/download").status_code == 404


def test_a_trip_with_only_a_video_can_be_published(client, admin, clip):
    client.post("/admin/trips/1/album", headers=admin)
    assert client.post("/admin/trips/1/publish", headers=admin).status_code == 409  # nothing yet
    video = send(client, admin, clip).json()
    trip = next(t for t in client.get("/admin/trips", headers=admin).json() if t["trip_id"] == 1)
    assert trip["state"] == "draft" and trip["cover_thumb_url"] == video["poster_url"]

    assert client.post("/admin/trips/1/publish", headers=admin).status_code == 200
    on_map = client.get("/public/albums").json()[0]
    assert (on_map["photo_count"], on_map["video_count"]) == (0, 1)
    assert on_map["cover"] == {"thumb_url": video["poster_url"], "url": video["poster_url"]}

    picture = client.get("/public/albums/krayova-2026-11-14/og.jpg")
    assert picture.status_code == 200 and picture.content[:2] == b"\xff\xd8"


def test_a_photo_stays_the_cover_when_there_is_a_video_too(client, admin, clip):
    client.post("/admin/trips/1/album", headers=admin)
    send(client, admin, clip)
    photo = upload(client, admin).json()
    client.post("/admin/trips/1/publish", headers=admin)
    assert client.get("/public/albums").json()[0]["cover"]["url"] == photo["url"]
