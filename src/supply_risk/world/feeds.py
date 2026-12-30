"""Earthquake and disaster alerts from USGS and GDACS.

Only dates are sent to the feeds. Places are matched here, so supplier
locations never leave the machine.
"""

import hashlib
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx2

MAX_WINDOW_DAYS = 31
# Younger windows may still change, so they are not saved.
_SETTLED = timedelta(days=7)
_USGS = (
    "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson"
    "&minmagnitude=5.5&starttime={start}&endtime={end}"
)
_GDACS = (
    "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
    "?eventlist=EQ;TC;FL&alertlevel=orange;red&fromdate={start}&todate={end}"
)

Fetch = Callable[[str], str]


class FeedError(Exception):
    """Raised when a feed cannot be read."""


@dataclass(frozen=True, slots=True)
class Event:
    """One reported disaster."""

    source: str
    title: str
    place: str
    day: date
    latitude: float
    longitude: float
    alert: str

    def describe(self) -> str:
        """Return the event as one line."""
        return (
            f"{self.day} {self.title} ({self.place}), alert {self.alert}, "
            f"source {self.source}"
        )


def download(url: str) -> str:
    """Return the body of a feed response."""
    response = httpx2.get(url, timeout=30, follow_redirects=True)
    response.raise_for_status()
    return response.text


class EventFeeds:
    """Reads both feeds and keeps a copy of settled responses."""

    def __init__(
        self,
        fetch: Fetch = download,
        cache_dir: Path | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._fetch = fetch
        self._cache_dir = cache_dir
        self._today = today

    def near(
        self,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
        radius_km: float = 300,
    ) -> list[Event]:
        """Return events within a distance of a point."""
        return [
            event
            for event in self._between(start, end)
            if _distance_km(latitude, longitude, event.latitude, event.longitude)
            <= radius_km
        ]

    def in_place(self, place: str, start: date, end: date) -> list[Event]:
        """Return events whose description names a country or city."""
        wanted = place.strip().casefold()
        if len(wanted) < 3:
            return []
        return [
            event
            for event in self._between(start, end)
            if wanted in f"{event.title} {event.place}".casefold()
        ]

    def _between(self, start: date, end: date) -> list[Event]:
        """Return all events that started in a window."""
        if not 0 <= (end - start).days <= MAX_WINDOW_DAYS:
            raise ValueError(f"The window must be 0 to {MAX_WINDOW_DAYS} days")
        # Both feeds treat the end date as its first moment.
        after = end + timedelta(days=1)
        usgs = self._load(_USGS.format(start=start, end=after), end)
        gdacs = self._load(_GDACS.format(start=start, end=after), end)
        events = [_from_usgs(item) for item in usgs]
        events += [_from_gdacs(item) for item in gdacs]
        return sorted(
            (event for event in events if start <= event.day <= end),
            key=lambda event: (event.day, event.source, event.title),
        )

    def _load(self, url: str, end: date) -> list[dict[str, Any]]:
        """Return a feed's entries, from the saved copy if there is one."""
        path = None
        if self._cache_dir and self._today() - end > _SETTLED:
            name = hashlib.sha256(url.encode()).hexdigest()[:24]
            path = self._cache_dir / f"{name}.json"
        try:
            saved = path is not None and path.exists()
            body = path.read_text("utf-8") if path and saved else self._fetch(url)
            # GDACS answers with an empty body when nothing matches.
            entries = json.loads(body)["features"] if body.strip() else []
        except (httpx2.HTTPError, OSError, ValueError, KeyError) as error:
            raise FeedError("A disaster feed is unavailable") from error
        if path and not saved:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, "utf-8")
        return entries


def _from_usgs(item: dict[str, Any]) -> Event:
    """Convert one USGS earthquake."""
    details = item["properties"]
    longitude, latitude = item["geometry"]["coordinates"][:2]
    return Event(
        source="USGS",
        title=f"Magnitude {details['mag']} earthquake",
        place=details["place"] or "unnamed place",
        day=date(1970, 1, 1) + timedelta(milliseconds=details["time"]),
        latitude=latitude,
        longitude=longitude,
        alert=details.get("alert") or "none",
    )


def _from_gdacs(item: dict[str, Any]) -> Event:
    """Convert one GDACS alert. A storm is reported at a single point."""
    details = item["properties"]
    longitude, latitude = item["geometry"]["coordinates"][:2]
    return Event(
        source="GDACS",
        title=details["name"],
        place=details.get("country") or "open sea",
        day=date.fromisoformat(details["fromdate"][:10]),
        latitude=latitude,
        longitude=longitude,
        alert=details["alertlevel"].lower(),
    )


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the distance between two points on the globe."""
    a1, o1, a2, o2 = map(math.radians, (lat1, lon1, lat2, lon2))
    half = (
        math.sin((a2 - a1) / 2) ** 2
        + math.cos(a1) * math.cos(a2) * math.sin((o2 - o1) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(half))
