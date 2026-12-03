from datetime import date

import pytest

import trips


@pytest.mark.parametrize(
    "destination, departure, slug",
    [
        ("Крайова", "2026-11-14", "krayova-2026-11-14"),
        ("Коледен базар в Будапеща!", "2026-12-05", "koleden-bazar-v-budapeshta-2026-12-05"),
        ("Щутгарт, Цюрих", "2026-03-01", "shtutgart-tsyurih-2026-03-01"),
        ("Одрин", "не е дата", "odrin"),
        ("???", "2026-01-02", "trip-2026-01-02"),
    ],
)
def test_links_are_readable_latin(destination, departure, slug):
    assert trips.make_slug(destination, departure) == slug


def test_a_trip_is_over_after_its_last_day():
    trip = {"departure_date": "2026-11-14", "return_date": "2026-11-16"}
    assert not trips.is_over(trip, date(2026, 11, 16))
    assert trips.is_over(trip, date(2026, 11, 17))


def test_a_one_day_trip_ends_on_its_departure_day():
    trip = {"departure_date": "2026-11-21", "return_date": None}
    assert trips.last_day(trip) == date(2026, 11, 21)
    assert trips.is_over(trip, date(2026, 11, 22))


def test_a_trip_without_dates_is_never_over():
    assert not trips.is_over({"departure_date": "", "return_date": None}, date(2030, 1, 1))
