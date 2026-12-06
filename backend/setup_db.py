"""Set up a database for the gallery: schema, tables, role, grants.

Usage:
    python setup_db.py [--dry-run]           the TEST project
    python setup_db.py --real [--dry-run]    the REAL project (go-live only)

Needs (environment or local-secrets.txt):
    GALLERY_ADMIN_DATABASE_URL  the postgres address of the project
    GALLERY_APP_DB_PASSWORD     password for gallery_app (24+ characters)
Optional: GALLERY_APP_SCHEMA (gallery), GALLERY_SOURCE_SCHEMA (public).

The REAL project is refused unless --real is given, and --real is refused
for any other project, so neither can happen by mistake. Always run with
--dry-run first: it does everything, checks it, and then undoes it.

This never changes or reads Management System data; it only adds the
gallery schema, the role and its grants (plus a read policy on trips if
row-level security is on there). It prints names and yes/no checks only -
no client data, no passwords.
"""
import sys

import psycopg

import schema
from config import setting

ROLE = "gallery_app"
REAL_REF = "xzuiykxsipenqlkzzgjt"  # the real Supabase project (same as Bus Check)


def verify(connection, app: str, src: str) -> bool:
    ok = True

    for table in schema.APP_TABLES:
        found = connection.execute(
            "SELECT to_regclass(%s) IS NOT NULL", (f"{app}.{table}",)
        ).fetchone()[0]
        print(f"table {app}.{table:8} {'ok' if found else 'MISSING'}")
        ok &= found

    print()
    for table, allowed in schema.READ_COLUMNS.items():
        columns = [
            row[0]
            for row in connection.execute(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                """,
                (src, table),
            )
        ]
        readable = [
            column for column in columns
            if connection.execute(
                "SELECT has_column_privilege(%s, %s, %s, 'SELECT')",
                (ROLE, f"{src}.{table}", column),
            ).fetchone()[0]
        ]
        right = sorted(readable) == sorted(allowed)
        print(f"{ROLE} reads {src}.{table}: {len(readable)} columns, "
              f"{len(columns) - len(readable)} hidden  {'ok' if right else 'WRONG'}")
        ok &= right

    for table in ("passengers", "bookings", "payments", "trip_buses", "trip_expenses", "offers"):
        if connection.execute(
            "SELECT to_regclass(%s) IS NOT NULL", (f"{src}.{table}",)
        ).fetchone()[0]:
            can = connection.execute(
                "SELECT has_any_column_privilege(%s, %s, 'SELECT')", (ROLE, f"{src}.{table}")
            ).fetchone()[0]
            print(f"{ROLE} can read {table}: {'YES - WRONG' if can else 'no  ok'}")
            ok &= not can

    return ok


def main():
    dry_run = "--dry-run" in sys.argv
    real = "--real" in sys.argv
    app = setting("GALLERY_APP_SCHEMA", "gallery")
    src = setting("GALLERY_SOURCE_SCHEMA", "public")
    url = setting("GALLERY_ADMIN_DATABASE_URL")
    password = setting("GALLERY_APP_DB_PASSWORD")

    if not url:
        sys.exit("GALLERY_ADMIN_DATABASE_URL is not set.")
    if REAL_REF in url and not real:
        sys.exit("Stopped: this is the REAL project. Add --real if that is what you mean.")
    if real and REAL_REF not in url:
        sys.exit("Stopped: --real was given, but this is not the real project.")
    if len(password) < 24:
        sys.exit("GALLERY_APP_DB_PASSWORD is missing or shorter than 24 characters.")

    print(f"Database: {'REAL' if real else 'TEST'} project{' (dry run)' if dry_run else ''}\n")

    with psycopg.connect(url) as connection:
        for table in schema.READ_COLUMNS:
            if not connection.execute(
                "SELECT to_regclass(%s) IS NOT NULL", (f"{src}.{table}",)
            ).fetchone()[0]:
                sys.exit(f"Stopped: {src}.{table} does not exist. Wrong database?")

        schema.setup(connection, app, src, ROLE, password)
        ok = verify(connection, app, src)

        if not ok:
            connection.rollback()
            sys.exit("\nStopped: a check failed. Nothing was saved.")
        if dry_run:
            connection.rollback()
            print("\nDry run: everything checked, nothing was saved.")
        else:
            connection.commit()
            print("\nDone: gallery schema, role and grants are in place.")


if __name__ == "__main__":
    main()
