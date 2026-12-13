"""Where the photo files are kept.

Two kinds, with the same calls (put, put_file, delete, url, exists, read,
open, and get for a part of a file):

  LocalStorage  a folder (GALLERY_MEDIA_DIR, default backend/media), served
                by the API at /media/<key>. For building and the demo.
  R2Storage     a Cloudflare R2 bucket (S3-compatible). For the live site:
                the server's own disk on Render is wiped on every deploy.
                Photos are served at /media/<key> by the API, which reads
                them from the bucket, so the site needs only one address.
                With GALLERY_R2_PUBLIC_URL (a public bucket address on a
                domain in Cloudflare) visitors load them straight from it.

R2 is used when GALLERY_R2_BUCKET is set. Its settings:
  GALLERY_R2_ACCOUNT_ID, GALLERY_R2_ACCESS_KEY_ID, GALLERY_R2_SECRET_ACCESS_KEY,
  GALLERY_R2_BUCKET, and optionally GALLERY_R2_PUBLIC_URL
"""
import re
import shutil
from pathlib import Path
from typing import BinaryIO

from config import setting

KEY = re.compile(r"[a-z0-9][a-z0-9/_.-]*\Z")
# A photo file never changes: a new photo always gets a new name
IMMUTABLE = "public, max-age=31536000, immutable"


def content_type(key: str) -> str:
    return "video/mp4" if key.endswith(".mp4") else "image/jpeg"


def check_key(key: str) -> str:
    # Only lower-case letters, digits, "/", "_", "-" and "."; no "..", no
    # empty part: such a key can only point inside the folder or bucket.
    # (Checking with resolve() is unreliable on Windows while another upload
    # is creating the same folder.)
    if not KEY.match(key) or ".." in key or "//" in key or key.endswith("/"):
        raise ValueError(f"Not a safe file key: {key!r}")
    return key


class LocalStorage:
    local = True

    def __init__(self, root: Path, base_url: str = "/media"):
        self.root = root.resolve()
        self.base_url = base_url.rstrip("/")

    def _path(self, key: str) -> Path:
        return self.root / check_key(key)

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        temporary.write_bytes(data)
        temporary.replace(path)

    def put_file(self, key: str, source: Path) -> None:
        """A large file (a video) copied from disk, never held in memory."""
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        shutil.copyfile(source, temporary)
        temporary.replace(path)

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def url(self, key: str) -> str:
        return f"{self.base_url}/{check_key(key)}"

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def open(self, key: str) -> BinaryIO | None:
        """The file to read in chunks, or None when it is gone."""
        try:
            return self._path(key).open("rb")
        except FileNotFoundError:
            return None


class R2Storage:
    local = False

    def __init__(self, account_id: str, access_key: str, secret_key: str,
                 bucket: str, public_url: str = "", client=None):
        if client is None:
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "s3",
                endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name="auto",
                config=Config(retries={"max_attempts": 3, "mode": "standard"}),
            )
        self.client = client
        self.bucket = bucket
        self.base_url = public_url.rstrip("/") or "/media"

    def put(self, key: str, data: bytes) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=check_key(key), Body=data,
            ContentType=content_type(key), CacheControl=IMMUTABLE,
        )

    def put_file(self, key: str, source: Path) -> None:
        """A large file (a video) sent from disk in parts."""
        self.client.upload_file(
            str(source), self.bucket, check_key(key),
            ExtraArgs={"ContentType": content_type(key), "CacheControl": IMMUTABLE},
        )

    def delete(self, key: str) -> None:
        # Deleting a missing object is not an error in S3 / R2
        self.client.delete_object(Bucket=self.bucket, Key=check_key(key))

    def url(self, key: str) -> str:
        return f"{self.base_url}/{check_key(key)}"

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=check_key(key))
            return True
        except self.client.exceptions.ClientError as error:
            if error.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    def read(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=check_key(key))["Body"].read()

    def open(self, key: str) -> BinaryIO | None:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=check_key(key))["Body"]
        except self.client.exceptions.NoSuchKey:
            return None

    def get(self, key: str, byte_range: str | None = None) -> dict | None:
        """The file, or a part of it (what a video player asks for while it
        plays): byte_range is "first-last", "first-" or "-count". Returns the
        body, the full size and the part's first and last byte; None when the
        file is gone; {"unsatisfiable": size} when the part lies past the end."""
        args = {"Bucket": self.bucket, "Key": check_key(key)}
        if byte_range:
            args["Range"] = f"bytes={byte_range}"
        try:
            answer = self.client.get_object(**args)
        except self.client.exceptions.NoSuchKey:
            return None
        except self.client.exceptions.ClientError as error:
            if error.response.get("Error", {}).get("Code") == "InvalidRange":
                size = self.client.head_object(Bucket=self.bucket, Key=args["Key"])["ContentLength"]
                return {"unsatisfiable": size}
            raise
        length = answer["ContentLength"]
        if "ContentRange" in answer:  # "bytes 0-99/1234"
            span, _, size = answer["ContentRange"].removeprefix("bytes ").partition("/")
            start, _, end = span.partition("-")
            return {"body": answer["Body"], "size": int(size), "first": int(start), "last": int(end)}
        return {"body": answer["Body"], "size": length, "first": None, "last": None}


def default_storage() -> LocalStorage | R2Storage:
    bucket = setting("GALLERY_R2_BUCKET")
    if bucket:
        needed = ("GALLERY_R2_ACCOUNT_ID", "GALLERY_R2_ACCESS_KEY_ID",
                  "GALLERY_R2_SECRET_ACCESS_KEY")
        missing = [name for name in needed if not setting(name)]
        if missing:
            raise RuntimeError(f"GALLERY_R2_BUCKET is set but these are missing: {', '.join(missing)}")
        return R2Storage(*(setting(name) for name in needed), bucket, setting("GALLERY_R2_PUBLIC_URL"))
    folder = setting("GALLERY_MEDIA_DIR") or str(Path(__file__).resolve().parent / "media")
    return LocalStorage(Path(folder))
