"""Start the API on the demo data (see demo_db.py), for building the app.

    .venv\\Scripts\\python run_demo.py

The demo login is admin@demo.test with the password GALLERY_DEMO_PASSWORD,
and the signing key GALLERY_DEMO_SECRET_KEY; both are made once in
local-secrets.txt. They only open the demo data. Photos go to
backend/media-demo.
"""
import os
import secrets
import sys
from pathlib import Path

import uvicorn

from config import setting

SECRETS = Path(__file__).with_name("local-secrets.txt")
DEMO_EMAIL = "admin@demo.test"


def demo_secret(key: str, length: int) -> str:
    value = setting(key)
    if not value:
        value = secrets.token_urlsafe(length)
        with SECRETS.open("a", encoding="utf-8") as file:
            file.write(f"\n{key}={value}\n")
        print(f"{key} was added to local-secrets.txt")
    return value


if __name__ == "__main__":
    url = setting("GALLERY_TEST_ADMIN_URL")
    if not url:
        raise SystemExit("GALLERY_TEST_ADMIN_URL is not set (TEST project only)")

    os.environ.update({
        "GALLERY_DATABASE_URL": url,
        "GALLERY_DB_ROLE": "gallery_demo_role",
        "GALLERY_APP_SCHEMA": "gallery_demo",
        "GALLERY_SOURCE_SCHEMA": "gallery_demo_src",
        "GALLERY_SECRET_KEY": demo_secret("GALLERY_DEMO_SECRET_KEY", 48),
        "GALLERY_FRONTEND_URL": "http://localhost:5175",
        "GALLERY_ADMIN_EMAIL": DEMO_EMAIL,
        "GALLERY_MEDIA_DIR": str(Path(__file__).with_name("media-demo")),
    })
    # Works when started from the repo root as well
    os.chdir(Path(__file__).resolve().parent)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import auth  # after the settings above

    os.environ["GALLERY_PASSWORD_HASH"] = auth.hash_password(demo_secret("GALLERY_DEMO_PASSWORD", 9))
    if "--site" in sys.argv:
        os.environ["GALLERY_PUBLIC_URL"] = "http://localhost:8000"
        uvicorn.run("server:site", host="127.0.0.1", port=8000)
    else:
        uvicorn.run("main:app", host="127.0.0.1", port=8003)
