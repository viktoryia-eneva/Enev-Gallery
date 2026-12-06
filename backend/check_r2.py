"""Check that the Cloudflare R2 keys work: save a tiny test file to the
bucket, read it back and delete it. Prints yes/no only, never the keys.

    .venv\\Scripts\\python check_r2.py [bucket]      (default: enev-gallery)

Reads GALLERY_R2_ACCOUNT_ID, GALLERY_R2_ACCESS_KEY_ID and
GALLERY_R2_SECRET_ACCESS_KEY from the environment or local-secrets.txt.
(GALLERY_R2_BUCKET is left out of local-secrets.txt on purpose: with it, the
demo would put its photos in the real bucket.)
"""
import re
import sys
import uuid

from config import setting
from storage import R2Storage

NAMES = ("GALLERY_R2_ACCOUNT_ID", "GALLERY_R2_ACCESS_KEY_ID", "GALLERY_R2_SECRET_ACCESS_KEY")

missing = [name for name in NAMES if not setting(name)]
if missing:
    sys.exit(f"Missing in local-secrets.txt: {', '.join(missing)}")

# What each value looks like (a pasted address or label is the usual mistake)
SHAPES = {"GALLERY_R2_ACCOUNT_ID": 32, "GALLERY_R2_ACCESS_KEY_ID": 32, "GALLERY_R2_SECRET_ACCESS_KEY": 64}
wrong = [f"{name} should be {length} letters/digits (0-9, a-f), it has {len(setting(name))}"
         for name, length in SHAPES.items()
         if not re.fullmatch(rf"[0-9a-f]{{{length}}}", setting(name))]
if setting("GALLERY_R2_ACCESS_KEY_ID") == setting("GALLERY_R2_ACCOUNT_ID"):
    wrong.append("GALLERY_R2_ACCESS_KEY_ID is the same as the account ID")
if wrong:
    sys.exit("\n".join(wrong))

bucket = sys.argv[1] if len(sys.argv) > 1 else "enev-gallery"
store = R2Storage(*(setting(name) for name in NAMES), bucket)
key = f"check/{uuid.uuid4().hex}.jpg"
data = b"enev-gallery check"

store.put(key, data)
print("save   ok")
print("read  ", "ok" if store.read(key) == data else "WRONG")
store.delete(key)
print("delete", "ok" if not store.exists(key) else "WRONG")
print(f"\nR2 works with bucket {bucket}.")
