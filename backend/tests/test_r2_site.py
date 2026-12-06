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
    finally:
        sys.modules.pop("main", None)
        if saved is not None:
            sys.modules["main"] = saved
