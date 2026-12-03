"""Admin login: one account (email and password) for the person who uploads
the photos. The password is stored only as an Argon2 hash in the settings.
Wrong tries are counted per address and lock it out for a while.
"""
import hmac
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from config import setting

password_hash = PasswordHash.recommended()

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 12


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_login(email: str, password: str) -> bool:
    saved_email = setting("GALLERY_ADMIN_EMAIL").strip().lower()
    saved_hash = setting("GALLERY_PASSWORD_HASH")
    if not saved_email or not saved_hash:
        raise RuntimeError("GALLERY_ADMIN_EMAIL or GALLERY_PASSWORD_HASH is not configured")
    # Always check the password, so a wrong email takes as long as a wrong password
    try:
        password_ok = password_hash.verify(password, saved_hash)
    except Exception:
        password_ok = False
    email_ok = hmac.compare_digest(email.strip().lower().encode(), saved_email.encode())
    return email_ok and password_ok


def _secret_key() -> str:
    key = setting("GALLERY_SECRET_KEY")
    if len(key) < 32:
        raise RuntimeError("GALLERY_SECRET_KEY is missing or too short")
    return key


def create_access_token() -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": "admin", "iat": now, "exp": now + timedelta(hours=TOKEN_EXPIRE_HOURS)}
    return jwt.encode(payload, _secret_key(), algorithm=ALGORITHM)


def verify_access_token(token: str) -> bool:
    try:
        payload = jwt.decode(token, _secret_key(), algorithms=[ALGORITHM])
    except jwt.InvalidTokenError:
        return False
    return hmac.compare_digest(str(payload.get("sub", "")), "admin")


# ---------------------------------------------------------------------------
# Brute-force protection: after MAX_FAILURES wrong tries from one address
# within LOCKOUT_SECONDS, that address waits. Kept in memory; a restart
# clears it.
# ---------------------------------------------------------------------------

MAX_FAILURES = 5
LOCKOUT_SECONDS = 15 * 60

_failures: dict[str, list[float]] = {}
_lock = threading.Lock()


def _recent(client: str, now: float) -> list[float]:
    attempts = [t for t in _failures.get(client, []) if now - t < LOCKOUT_SECONDS]
    if attempts:
        _failures[client] = attempts
    else:
        _failures.pop(client, None)
    return attempts


def retry_after(client: str) -> int:
    """Seconds until this client may try again (0 = not blocked)."""
    now = time.monotonic()
    with _lock:
        attempts = _recent(client, now)
        if len(attempts) < MAX_FAILURES:
            return 0
        return max(1, int(attempts[0] + LOCKOUT_SECONDS - now) + 1)


def record_failure(client: str) -> None:
    now = time.monotonic()
    with _lock:
        if len(_failures) > 10_000:
            for key in list(_failures):
                _recent(key, now)
        _recent(client, now)
        _failures.setdefault(client, []).append(now)


def clear_failures(client: str | None = None) -> None:
    with _lock:
        if client is None:
            _failures.clear()
        else:
            _failures.pop(client, None)
