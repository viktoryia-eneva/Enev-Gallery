"""Live, the photos live in R2 and the API hands them out at /media."""
import importlib
import sys

from fastapi.testclient import TestClient

import storage
from test_storage import FakeS3


def test_photos_from_r2_are_served_at_the_sites_own_address(monkeypatch):
    s3 = FakeS3()
    monkeypatch.setattr(storage, "default_storage",
                        lambda: storage.R2Storage("acc", "id", "secret", "photos", client=s3))
    saved = sys.modules.pop("main", None)
    try:
        main = importlib.import_module("main")
        main.storage.put("krayova-2026-11-14/a.jpg", b"jpeg")
        client = TestClient(main.app)
        photo = client.get("/media/krayova-2026-11-14/a.jpg")
        assert photo.status_code == 200 and photo.content == b"jpeg"
        assert "immutable" in photo.headers["cache-control"]
        assert client.get("/media/krayova-2026-11-14/missing.jpg").status_code == 404
        assert client.get("/media/../local-secrets.txt").status_code == 404
        assert photo.headers["content-type"] == "image/jpeg"

        # A video player asks for parts of the file
        main.storage.client.put_object("photos", "krayova-2026-11-14/v.mp4", b"0123456789",
                                       "video/mp4", storage.IMMUTABLE)
        part = client.get("/media/krayova-2026-11-14/v.mp4", headers={"Range": "bytes=0-3"})
        assert part.status_code == 206 and part.content == b"0123"
        assert part.headers["content-range"] == "bytes 0-3/10"
        assert part.headers["content-type"] == "video/mp4"
        assert part.headers["accept-ranges"] == "bytes"
        whole = client.get("/media/krayova-2026-11-14/v.mp4")
        assert whole.status_code == 200 and whole.headers["content-length"] == "10"
        assert client.get("/media/krayova-2026-11-14/v.mp4",
                          headers={"Range": "bytes=50-"}).status_code == 416
    finally:
        sys.modules.pop("main", None)
        if saved is not None:
            sys.modules["main"] = saved
