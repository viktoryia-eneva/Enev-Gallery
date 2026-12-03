from datetime import datetime, timezone

from conftest import APP, TEST_EMAIL, TEST_PASSWORD


def test_admin_pages_need_a_login(client):
    assert client.get("/admin/trips").status_code == 401
    assert client.get("/admin/trips", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_wrong_email_or_password_is_refused(client):
    for body in ({"email": TEST_EMAIL, "password": "wrong"},
                 {"email": "someone@example.test", "password": TEST_PASSWORD}):
        assert client.post("/auth/login", json=body).status_code == 401


def test_email_is_not_case_sensitive(client):
    body = {"email": "  Admin@Example.TEST ", "password": TEST_PASSWORD}
    assert client.post("/auth/login", json=body).status_code == 200


def test_too_many_wrong_passwords_lock_the_address(client):
    wrong = {"email": TEST_EMAIL, "password": "wrong"}
    for _ in range(5):
        assert client.post("/auth/login", json=wrong).status_code == 401
    blocked = client.post("/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


def test_admin_sees_only_finished_trips_since_2026(client, admin):
    trips = client.get("/admin/trips", headers=admin).json()
    assert [t["destination"] for t in trips] == ["Одрин", "Крайова"]
    assert all(t["state"] == "empty" for t in trips)
    assert "price_cents" not in trips[0]


def test_opening_an_album_makes_a_readable_link_once(client, admin):
    first = client.post("/admin/trips/1/album", headers=admin)
    again = client.post("/admin/trips/1/album", headers=admin)
    assert first.status_code == again.status_code == 200
    assert first.json()["slug"] == again.json()["slug"] == "krayova-2026-11-14"
    assert first.json()["status"] == "draft"


def test_a_trip_that_is_not_over_gets_no_album(client, admin):
    assert client.post("/admin/trips/3/album", headers=admin).status_code == 409
    assert client.post("/admin/trips/999/album", headers=admin).status_code == 404


def test_public_sees_published_albums_only(client, admin, db):
    client.post("/admin/trips/1/album", headers=admin)
    client.post("/admin/trips/2/album", headers=admin)
    assert client.get("/public/albums").json() == []
    assert client.get("/public/albums/krayova-2026-11-14").status_code == 404

    db.execute(
        f"""
        INSERT INTO {APP}.places (lookup, name_bg, name_en, country_bg, country_en, lat, lng)
        VALUES ('крайова', 'Крайова', 'Craiova', 'Румъния', 'Romania', 44.3302, 23.7949)
        """
    )
    db.execute(
        f"""
        UPDATE {APP}.albums SET status = 'published', published_at = %s,
               place_id = (SELECT id FROM {APP}.places WHERE lookup = 'крайова')
        WHERE trip_id = 1
        """,
        (datetime.now(timezone.utc),),
    )

    albums = client.get("/public/albums").json()
    assert [a["slug"] for a in albums] == ["krayova-2026-11-14"]
    assert albums[0]["place"]["name"] == {"bg": "Крайова", "en": "Craiova"}
    page = client.get("/public/albums/krayova-2026-11-14").json()
    assert page["photos"] == [] and page["destination"] == "Крайова"

    states = {t["destination"]: t["state"] for t in client.get("/admin/trips", headers=admin).json()}
    assert states == {"Крайова": "published", "Одрин": "empty"}


def test_admin_answers_are_not_indexed(client):
    response = client.get("/admin/trips")
    assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
