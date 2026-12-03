import places


def test_destinations_are_remembered_by_a_simple_key():
    assert places.lookup_key("  Крайова\n ") == "крайова"
    assert places.lookup_key("Коледен   базар в Крайова") == "коледен базар в крайова"


def test_a_city_is_found_with_bulgarian_and_english_names(fake_map_search):
    place = places.find("Крайова")
    assert place == {
        "name_bg": "Крайова", "name_en": "Craiova",
        "country_bg": "Румъния", "country_en": "Romania",
        "lat": 44.3302, "lng": 23.7949,
    }


def test_a_longer_name_still_finds_the_city_in_it(fake_map_search):
    place = places.find("Коледен базар в Крайова")
    assert place["name_en"] == "Craiova"
    assert fake_map_search[0] == "Коледен базар в Крайова"
    assert "Крайова" in fake_map_search


def test_nothing_clear_means_ask_the_admin(fake_map_search):
    assert places.find("Уикенд с изненада") is None
    assert places.find("   ") is None


def test_only_towns_count_when_guessing_but_the_admin_may_pick_anything(fake_map_search):
    assert places.find("Рилски манастир") is None
    assert places.find_any("Рилски манастир")["name_en"] == "Rila Monastery"


def test_no_internet_means_ask_the_admin(monkeypatch):
    def broken(text):
        raise OSError("no network")

    monkeypatch.setattr(places, "search", broken)
    assert places.find("Крайова") is None
    assert places.find_any("Крайова") is None


def test_the_english_name_comes_from_the_region_when_the_town_has_none(monkeypatch):
    results = [
        {"lat": "41.67", "lon": "26.55", "addresstype": "city", "name": "Одрин",
         "namedetails": {"name": "Edirne Merkez", "name:bg": "Одрин"}, "address": {"country_code": "tr"}},
        {"lat": "41.18", "lon": "26.62", "addresstype": "province", "name": "Одрин",
         "namedetails": {"name": "Edirne", "name:bg": "Одрин", "name:en": "Edirne"}, "address": {"country_code": "tr"}},
    ]
    monkeypatch.setattr(places, "search", lambda text: results)
    place = places.find("Одрин")
    assert (place["name_bg"], place["name_en"], place["lat"]) == ("Одрин", "Edirne", 41.67)
