"""Make the hash for the admin password (GALLERY_PASSWORD_HASH).

Usage: python make_password_hash.py
The password is typed without being shown; only the hash is printed.
"""
from getpass import getpass

import auth

password = getpass("Admin password: ")
if len(password) < 12:
    raise SystemExit("Use at least 12 characters.")
if getpass("Again: ") != password:
    raise SystemExit("The two passwords are different.")
print("GALLERY_PASSWORD_HASH=" + auth.hash_password(password))
