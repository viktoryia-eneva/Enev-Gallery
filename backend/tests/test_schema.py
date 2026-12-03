import psycopg
import pytest

from conftest import APP, SRC, as_app


def test_app_reads_trip_name_and_dates(db):
    with as_app(db):
        rows = db.execute(
            f"SELECT id, destination, departure_date, return_date FROM {SRC}.trips ORDER BY id"
        ).fetchall()
    assert rows[0] == (1, "Крайова", "2026-11-14", "2026-11-16")


@pytest.mark.parametrize(
    "query",
    [
        f"SELECT * FROM {SRC}.trips",
        f"SELECT price_cents FROM {SRC}.trips",
        f"SELECT hotel FROM {SRC}.trips",
        f"SELECT meeting_point FROM {SRC}.trips",
        f"SELECT full_name FROM {SRC}.passengers",
        f"SELECT egn FROM {SRC}.passengers",
        f"SELECT phone FROM {SRC}.bookings",
        f"SELECT id FROM {SRC}.bookings",
    ],
)
def test_app_cannot_read_people_money_or_anything_unlisted(db, query):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_app(db):
            db.execute(query)


@pytest.mark.parametrize(
    "query",
    [
        f"UPDATE {SRC}.trips SET destination = 'x' WHERE id = 1",
        f"DELETE FROM {SRC}.trips WHERE id = 1",
        f"INSERT INTO {SRC}.trips (destination, departure_date) VALUES ('x', 'y')",
    ],
)
def test_app_never_writes_management_tables(db, query):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_app(db):
            db.execute(query)


def add_album_with_photo(db, trip_id=1, slug="krayova-2026-11-14"):
    with as_app(db):
        db.execute(f"INSERT INTO {APP}.albums (trip_id, slug) VALUES (%s, %s)", (trip_id, slug))
        return db.execute(
            f"""
            INSERT INTO {APP}.photos (trip_id, position, file_key, thumb_key, width, height, bytes)
            VALUES (%s, 0, %s, %s, 2400, 1600, 900000) RETURNING id
            """,
            (trip_id, f"{slug}/a.jpg", f"{slug}/a-thumb.jpg"),
        ).fetchone()[0]


def test_app_manages_its_own_albums_and_photos(db):
    photo = add_album_with_photo(db)
    with as_app(db):
        db.execute(f"UPDATE {APP}.albums SET cover_photo_id = %s WHERE trip_id = 1", (photo,))
        db.execute(f"DELETE FROM {APP}.photos WHERE id = %s", (photo,))
        cover = db.execute(f"SELECT cover_photo_id FROM {APP}.albums WHERE trip_id = 1").fetchone()
    assert cover == (None,), "deleting the cover photo clears the cover"


def test_a_published_album_needs_a_publish_time(db):
    add_album_with_photo(db)
    with pytest.raises(psycopg.errors.CheckViolation):
        with as_app(db):
            db.execute(f"UPDATE {APP}.albums SET status = 'published' WHERE trip_id = 1")


@pytest.mark.parametrize("slug", ["Krayova", "krayova--2026", "-x", "крайова", "a b"])
def test_links_are_plain_lowercase_words(db, slug):
    with pytest.raises(psycopg.errors.CheckViolation):
        with as_app(db):
            db.execute(f"INSERT INTO {APP}.albums (trip_id, slug) VALUES (1, %s)", (slug,))


def test_deleting_a_trip_in_the_management_system_removes_its_album(db):
    add_album_with_photo(db)
    db.execute(f"DELETE FROM {SRC}.bookings WHERE trip_id = 1")
    db.execute(f"DELETE FROM {SRC}.trips WHERE id = 1")
    left = db.execute(f"SELECT count(*) FROM {APP}.photos").fetchone()[0]
    assert left == 0


def test_other_roles_see_no_gallery_rows(db):
    add_album_with_photo(db)
    db.execute("DROP ROLE IF EXISTS gallery_pytest_other")
    db.execute("CREATE ROLE gallery_pytest_other NOLOGIN")
    try:
        db.execute(f"GRANT USAGE ON SCHEMA {APP} TO gallery_pytest_other")
        db.execute(f"GRANT SELECT ON {APP}.albums TO gallery_pytest_other")
        db.execute("GRANT gallery_pytest_other TO CURRENT_USER WITH SET TRUE, INHERIT FALSE")
        with db.transaction():
            db.execute("SET LOCAL ROLE gallery_pytest_other")
            seen = db.execute(f"SELECT count(*) FROM {APP}.albums").fetchone()[0]
        assert seen == 0, "row-level security hides albums from other roles"
    finally:
        db.execute(f"REVOKE ALL ON {APP}.albums FROM gallery_pytest_other")
        db.execute(f"REVOKE ALL ON SCHEMA {APP} FROM gallery_pytest_other")
        db.execute("DROP ROLE gallery_pytest_other")
