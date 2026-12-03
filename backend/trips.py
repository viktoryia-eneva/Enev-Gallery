"""Reading trips from the Management System: dates and the album link.

The Management System keeps dates as text ("2026-11-14"); a trip is over
after 23:59 Sofia time on its last day (the return date, or the departure
day for a one-day trip).
"""
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

SOFIA = ZoneInfo("Europe/Sofia")


def parse_day(text: str | None) -> date | None:
    try:
        return date.fromisoformat((text or "").strip()[:10])
    except ValueError:
        return None


def last_day(trip: dict) -> date | None:
    days = [d for d in (parse_day(trip.get("departure_date")),
                        parse_day(trip.get("return_date"))) if d]
    return max(days) if days else None


def today() -> date:
    return datetime.now(SOFIA).date()


def is_over(trip: dict, on: date | None = None) -> bool:
    last = last_day(trip)
    return last is not None and last < (on or today())


# Bulgarian -> Latin by the official Bulgarian transliteration (2009),
# used only to build readable links like /krayova-2026-11-14
_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
    "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sht", "ъ": "a",
    "ь": "y", "ю": "yu", "я": "ya",
}


def to_latin(text: str) -> str:
    return "".join(_LATIN.get(ch, ch) for ch in text.lower())


def make_slug(destination: str, departure_date: str | None) -> str:
    words = re.sub(r"[^a-z0-9]+", "-", to_latin(destination)).strip("-")
    words = "-".join(words.split("-")[:6]) or "trip"
    day = parse_day(departure_date)
    return f"{words}-{day.isoformat()}" if day else words
