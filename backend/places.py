"""Finding a trip's destination on the map.

The destination text from the Management System ("Крайова",
"Коледен базар в Крайова") is looked up once in OpenStreetMap's search
(Nominatim) and the answer is kept in the places table, so the same
destination is never searched again. Only the destination text is sent -
never anything about people. If nothing fits, the admin is asked.

Nominatim's rules: at most one request per second and a real User-Agent.
"""
import json
import re
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SEARCH_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "photo-gallery-place-lookup/1.0"
# Europe and Turkey: trips go around Bulgaria and through Europe
VIEWBOX = "-25,72,45,34"
SETTLEMENTS = {"city", "town", "village", "municipality", "hamlet", "island"}

COUNTRIES = {
    "bg": ("България", "Bulgaria"), "ro": ("Румъния", "Romania"),
    "rs": ("Сърбия", "Serbia"), "mk": ("Северна Македония", "North Macedonia"),
    "gr": ("Гърция", "Greece"), "tr": ("Турция", "Türkiye"),
    "al": ("Албания", "Albania"), "me": ("Черна гора", "Montenegro"),
    "ba": ("Босна и Херцеговина", "Bosnia and Herzegovina"),
    "xk": ("Косово", "Kosovo"), "hr": ("Хърватия", "Croatia"),
    "si": ("Словения", "Slovenia"), "hu": ("Унгария", "Hungary"),
    "at": ("Австрия", "Austria"), "cz": ("Чехия", "Czechia"),
    "sk": ("Словакия", "Slovakia"), "pl": ("Полша", "Poland"),
    "de": ("Германия", "Germany"), "it": ("Италия", "Italy"),
    "fr": ("Франция", "France"), "es": ("Испания", "Spain"),
    "pt": ("Португалия", "Portugal"), "ch": ("Швейцария", "Switzerland"),
    "nl": ("Нидерландия", "Netherlands"), "be": ("Белгия", "Belgium"),
    "md": ("Молдова", "Moldova"), "ua": ("Украйна", "Ukraine"),
    "cy": ("Кипър", "Cyprus"), "mt": ("Малта", "Malta"),
    "gb": ("Великобритания", "United Kingdom"), "ie": ("Ирландия", "Ireland"),
    "dk": ("Дания", "Denmark"), "se": ("Швеция", "Sweden"),
    "no": ("Норвегия", "Norway"), "fi": ("Финландия", "Finland"),
    "lt": ("Литва", "Lithuania"), "lv": ("Латвия", "Latvia"),
    "ee": ("Естония", "Estonia"), "lu": ("Люксембург", "Luxembourg"),
}

_lock = threading.Lock()
_last_call = 0.0


def lookup_key(destination: str) -> str:
    """How a destination is remembered: lower-case, single spaces."""
    return re.sub(r"\s+", " ", destination).strip().lower()[:200]


def search(text: str) -> list[dict]:
    """Raw Nominatim results (Bulgarian names first). Tests replace this."""
    global _last_call
    query = urlencode({
        "q": text, "format": "jsonv2", "limit": 5, "addressdetails": 1,
        "namedetails": 1, "accept-language": "bg,en", "viewbox": VIEWBOX, "bounded": 1,
    })
    with _lock:
        wait = 1.1 - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        request = Request(f"{SEARCH_URL}?{query}", headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=10) as response:
                return json.load(response)
        finally:
            _last_call = time.monotonic()


def _place(result: dict) -> dict:
    names = result.get("namedetails") or {}
    code = ((result.get("address") or {}).get("country_code") or "").lower()
    country_bg, country_en = COUNTRIES.get(code, ("", ""))
    name_bg = names.get("name:bg") or result.get("name") or names.get("name") or ""
    name_en = names.get("name:en") or names.get("int_name") or names.get("name") or name_bg
    return {
        "name_bg": name_bg[:120],
        "name_en": name_en[:120],
        "country_bg": country_bg or ((result.get("address") or {}).get("country") or "")[:80],
        "country_en": country_en,
        "lat": float(result["lat"]),
        "lng": float(result["lon"]),
    }


# A city beats the municipality of the same name ("Edirne" over "Edirne Merkez")
_PREFERENCE = {"city": 0, "town": 1, "village": 2, "hamlet": 3, "island": 4, "municipality": 5}


def _first(results: list[dict], settlements_only: bool) -> dict | None:
    candidates = results
    if settlements_only:
        candidates = [r for r in results if r.get("addresstype") in SETTLEMENTS]
        candidates = sorted(candidates, key=lambda r: _PREFERENCE[r["addresstype"]])
    if not candidates:
        return None
    best = candidates[0]
    names = best.get("namedetails") or {}
    if not names.get("name:en") and names.get("name:bg"):
        # Some towns have no English name of their own, but the region with
        # the same Bulgarian name has it (Одрин: "Edirne Merkez" -> "Edirne")
        for other in results:
            other_names = other.get("namedetails") or {}
            if other_names.get("name:bg") == names["name:bg"] and other_names.get("name:en"):
                best = {**best, "namedetails": {**names, "name:en": other_names["name:en"]}}
                break
    return _place(best)


def find(destination: str) -> dict | None:
    """The place of a destination, or None when it is not clear.

    First the whole text; then each capitalised word on its own, so
    "Коледен базар в Крайова" still lands on Craiova. Only towns and
    villages count here; anything else is left to the admin."""
    text = re.sub(r"\s+", " ", destination).strip()
    if not text:
        return None
    try:
        found = _first(search(text), settlements_only=True)
        if found:
            return found
        words = [w for w in re.findall(r"[^\W\d_][\w-]*", text) if len(w) >= 3 and w[0].isupper()]
        for word in words[1:] + words[:1]:  # the first word is often "Коледен", "Уикенд"...
            found = _first(search(word), settlements_only=True)
            if found:
                return found
    except (OSError, ValueError, KeyError):
        return None
    return None


def find_any(text: str) -> dict | None:
    """What the admin typed ("Рилски манастир"): the first match of any kind."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    try:
        return _first(search(text), settlements_only=False)
    except (OSError, ValueError, KeyError):
        return None
