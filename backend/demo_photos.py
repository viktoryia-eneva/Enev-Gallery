"""Fill the demo trips with free sample photos and publish them, so the
public map has something to show. Demo data only (TEST project).

    .venv\\Scripts\\python demo_photos.py

The photos are free samples from picsum.photos (Unsplash licence); the
logo is added by the same code that handles real uploads.
"""
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from config import setting

ALBUMS = {  # trip id in demo_db.TRIPS -> sample photo ids
    1: [1040, 1065, 1047, 1043, 1015, 1036, 1050, 1001],
    2: [1057, 1026, 1011],
    3: [1067, 1050, 1044, 1039],
    4: [1015, 1016, 1036],
    5: [1043, 1047],
}


def main():
    url = setting("GALLERY_TEST_ADMIN_URL")
    if not url:
        sys.exit("GALLERY_TEST_ADMIN_URL is not set (TEST project only).")
    os.environ.update({
        "GALLERY_DATABASE_URL": url,
        "GALLERY_DB_ROLE": "gallery_demo_role",
        "GALLERY_APP_SCHEMA": "gallery_demo",
        "GALLERY_SOURCE_SCHEMA": "gallery_demo_src",
        "GALLERY_SECRET_KEY": "demo-photos-only-key-0123456789abcdef0123",
        "GALLERY_ADMIN_EMAIL": "admin@demo.test",
        "GALLERY_MEDIA_DIR": str(Path(__file__).with_name("media-demo")),
    })
    import auth
    os.environ["GALLERY_PASSWORD_HASH"] = auth.hash_password("demo-photos-only")
    from fastapi.testclient import TestClient

    import main as api

    client = TestClient(api.app)
    token = client.post("/auth/login", json={"email": "admin@demo.test", "password": "demo-photos-only"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    for trip_id, ids in ALBUMS.items():
        album = client.post(f"/admin/trips/{trip_id}/album", headers=headers).json()
        if len(album["photos"]) < len(ids):
            for photo_id in ids[len(album["photos"]):]:
                data = urlopen(Request(f"https://picsum.photos/id/{photo_id}/2400/1600",
                                       headers={"User-Agent": "demo"}), timeout=30).read()
                client.post(f"/admin/trips/{trip_id}/photos", headers=headers,
                            files={"file": (f"{photo_id}.jpg", data, "image/jpeg")})
        result = client.post(f"/admin/trips/{trip_id}/publish", headers=headers)
        print(trip_id, album["destination"], result.status_code)


if __name__ == "__main__":
    main()
