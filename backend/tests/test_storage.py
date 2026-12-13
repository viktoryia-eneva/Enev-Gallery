from concurrent.futures import ThreadPoolExecutor

import pytest

from storage import LocalStorage


def test_files_are_saved_served_and_deleted(tmp_path):
    store = LocalStorage(tmp_path)
    store.put("krayova-2026-11-14/a.jpg", b"jpeg")
    assert (tmp_path / "krayova-2026-11-14" / "a.jpg").read_bytes() == b"jpeg"
    assert store.url("krayova-2026-11-14/a.jpg") == "/media/krayova-2026-11-14/a.jpg"
    store.delete("krayova-2026-11-14/a.jpg")
    store.delete("krayova-2026-11-14/a.jpg")  # deleting twice is fine
    assert not (tmp_path / "krayova-2026-11-14" / "a.jpg").exists()


def test_many_uploads_into_a_new_folder_at_once(tmp_path):
    store = LocalStorage(tmp_path)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda i: store.put(f"new-album/{i}.jpg", b"x"), range(40)))
    assert len(list((tmp_path / "new-album").iterdir())) == 40


@pytest.mark.parametrize("key", ["../x.jpg", "a/../../x.jpg", "/etc/passwd", "C:/x.jpg", "a\b.jpg", "a//b.jpg", "A.jpg", "", "a/"])
def test_keys_cannot_leave_the_folder(tmp_path, key):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path).put(key, b"x")


# --- Cloudflare R2 (an S3 client in memory, so no account is needed) ---

import io

from storage import R2Storage, default_storage


class FakeS3:
    class exceptions:
        class ClientError(Exception):
            def __init__(self, code):
                self.response = {"Error": {"Code": code}}

        class NoSuchKey(ClientError):
            def __init__(self):
                super().__init__("NoSuchKey")

    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType, CacheControl):
        self.objects[(Bucket, Key)] = (Body, ContentType, CacheControl)

    def upload_file(self, Filename, Bucket, Key, ExtraArgs):
        with open(Filename, "rb") as source:
            self.put_object(Bucket, Key, source.read(), **ExtraArgs)

    def get_object(self, Bucket, Key, Range=None):
        if (Bucket, Key) not in self.objects:
            raise self.exceptions.NoSuchKey()
        data = self.objects[(Bucket, Key)][0]
        if Range is None:
            return {"Body": io.BytesIO(data), "ContentLength": len(data)}
        # As S3 / R2 answer "bytes=a-b", "bytes=a-" and "bytes=-n"
        first, _, last = Range.removeprefix("bytes=").partition("-")
        if first == "":
            first, last = max(0, len(data) - int(last)), len(data) - 1
        else:
            first, last = int(first), min(int(last) if last else len(data) - 1, len(data) - 1)
        if first >= len(data):
            raise self.exceptions.ClientError("InvalidRange")
        part = data[first:last + 1]
        return {"Body": io.BytesIO(part), "ContentLength": len(part),
                "ContentRange": f"bytes {first}-{last}/{len(data)}"}

    def head_object(self, Bucket, Key):
        if (Bucket, Key) not in self.objects:
            raise self.exceptions.ClientError("404")
        return {"ContentLength": len(self.objects[(Bucket, Key)][0])}

    def delete_object(self, Bucket, Key):
        self.objects.pop((Bucket, Key), None)


def test_r2_saves_reads_and_deletes_photos():
    s3 = FakeS3()
    store = R2Storage("acc", "id", "secret", "photos", "https://snimki.example.test/", client=s3)
    assert R2Storage("acc", "id", "secret", "photos", client=s3).url("a/b.jpg") == "/media/a/b.jpg"
    store.put("krayova-2026-11-14/a.jpg", b"jpeg")
    body, kind, cache = s3.objects[("photos", "krayova-2026-11-14/a.jpg")]
    assert (body, kind) == (b"jpeg", "image/jpeg") and "immutable" in cache
    assert store.url("krayova-2026-11-14/a.jpg") == "https://snimki.example.test/krayova-2026-11-14/a.jpg"
    assert store.exists("krayova-2026-11-14/a.jpg") and store.read("krayova-2026-11-14/a.jpg") == b"jpeg"
    assert store.open("krayova-2026-11-14/a.jpg").read() == b"jpeg"
    store.delete("krayova-2026-11-14/a.jpg")
    store.delete("krayova-2026-11-14/a.jpg")
    assert not store.exists("krayova-2026-11-14/a.jpg") and store.open("krayova-2026-11-14/a.jpg") is None


@pytest.mark.parametrize("key", ["../x.jpg", "a//b.jpg", "A.jpg", ""])
def test_r2_keys_are_checked_too(key):
    with pytest.raises(ValueError):
        R2Storage("acc", "id", "secret", "photos", "https://x.test", client=FakeS3()).put(key, b"x")


def test_r2_is_chosen_only_with_all_its_settings(monkeypatch, tmp_path):
    # Only the environment counts here, not the real keys in local-secrets.txt
    import config
    monkeypatch.setattr(config, "SECRETS_FILE", tmp_path / "no-secrets.txt")
    monkeypatch.setenv("GALLERY_MEDIA_DIR", str(tmp_path))
    monkeypatch.delenv("GALLERY_R2_BUCKET", raising=False)
    assert default_storage().local
    monkeypatch.setenv("GALLERY_R2_BUCKET", "photos")
    for name in ("GALLERY_R2_ACCOUNT_ID", "GALLERY_R2_ACCESS_KEY_ID",
                 "GALLERY_R2_SECRET_ACCESS_KEY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(RuntimeError, match="GALLERY_R2_SECRET_ACCESS_KEY"):
        default_storage()


def test_r2_videos_are_saved_from_disk_and_served_in_parts(tmp_path):
    s3 = FakeS3()
    store = R2Storage("acc", "id", "secret", "photos", client=s3)
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"0123456789")
    store.put_file("trip/v.mp4", clip)
    assert s3.objects[("photos", "trip/v.mp4")][1] == "video/mp4"

    whole = store.get("trip/v.mp4")
    assert whole["body"].read() == b"0123456789" and whole["size"] == 10 and whole["first"] is None
    part = store.get("trip/v.mp4", "2-4")
    assert part["body"].read() == b"234" and (part["first"], part["last"], part["size"]) == (2, 4, 10)
    assert store.get("trip/v.mp4", "-3")["body"].read() == b"789"
    assert store.get("trip/v.mp4", "20-") == {"unsatisfiable": 10}
    assert store.get("trip/missing.mp4") is None


def test_local_videos_are_copied_from_disk(tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"video")
    store = LocalStorage(tmp_path / "media")
    store.put_file("trip/v.mp4", clip)
    assert store.read("trip/v.mp4") == b"video"
