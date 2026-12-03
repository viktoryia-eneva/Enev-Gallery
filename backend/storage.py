"""Where the photo files are kept.

For now the files live in a folder on the server (GALLERY_MEDIA_DIR,
default backend/media) and are served at /media/<key>. When the app goes
live this is swapped for Cloudflare R2 behind the same three calls:
put, delete and url.
"""
import re
from pathlib import Path

from config import setting

KEY = re.compile(r"[a-z0-9][a-z0-9/_.-]*\Z")


class LocalStorage:
    def __init__(self, root: Path, base_url: str = "/media"):
        self.root = root.resolve()
        self.base_url = base_url.rstrip("/")

    def _path(self, key: str) -> Path:
        # Only lower-case letters, digits, "/", "_", "-" and "."; no "..", no
        # empty part: such a key can only point inside the folder. (Checking
        # with resolve() is unreliable on Windows while another upload is
        # creating the same folder.)
        if not KEY.match(key) or ".." in key or "//" in key or key.endswith("/"):
            raise ValueError(f"Not a safe file key: {key!r}")
        return self.root / key

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        temporary.write_bytes(data)
        temporary.replace(path)

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def url(self, key: str) -> str:
        self._path(key)
        return f"{self.base_url}/{key}"

    def file(self, key: str) -> Path:
        return self._path(key)


def default_storage() -> LocalStorage:
    folder = setting("GALLERY_MEDIA_DIR") or str(Path(__file__).resolve().parent / "media")
    return LocalStorage(Path(folder))
