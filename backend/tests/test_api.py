from conftest import TEST_EMAIL, TEST_PASSWORD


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


def test_admin_answers_are_not_indexed(client):
    response = client.get("/admin/trips")
    assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
