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
