"""Tests for the disaster feeds, using saved real responses."""

from datetime import date
from pathlib import Path

import pytest

from supply_risk.world.feeds import EventFeeds, FeedError

FIXTURES = Path(__file__).parents[1] / "fixtures"
START, END = date(2024, 3, 20), date(2024, 4, 3)
HUALIEN = (23.99, 121.6)


def saved(url: str) -> str:
    """Return the saved response for a feed."""
    source = "usgs" if "usgs" in url else "gdacs"
    return (FIXTURES / f"{source}_april_2024.json").read_text("utf-8")


def test_finds_the_earthquake_in_both_feeds() -> None:
    """The April 2024 Taiwan earthquake is found near Hualien."""
    events = EventFeeds(saved).near(*HUALIEN, START, END)
    assert {event.source for event in events} == {"USGS", "GDACS"}
    assert all(START <= event.day <= END for event in events)


def test_far_places_have_no_events() -> None:
    """Distance and names are both checked."""
    feeds = EventFeeds(saved)
    assert feeds.near(51.05, 13.74, START, END) == []
    assert feeds.in_place("Austria", START, END) == []
    assert feeds.in_place("taiwan", START, END)


def test_places_are_never_sent() -> None:
    """Only dates appear in the requested addresses."""
    asked: list[str] = []

    def record(url: str) -> str:
        """Remember the address."""
        asked.append(url)
        return ""

    assert EventFeeds(record).near(*HUALIEN, START, END) == []
    assert asked and not any("121.6" in url or "23.99" in url for url in asked)


def test_settled_responses_are_replayed(tmp_path: Path) -> None:
    """An old window is downloaded once."""
    calls: list[str] = []

    def count(url: str) -> str:
        """Count downloads."""
        calls.append(url)
        return saved(url)

    feeds = EventFeeds(count, tmp_path)
    assert feeds.in_place("Taiwan", START, END) == feeds.in_place("Taiwan", START, END)
    assert len(calls) == 2


def test_bad_responses_and_windows_are_refused() -> None:
    """A broken feed is reported, and long windows are not requested."""
    with pytest.raises(FeedError):
        EventFeeds(lambda url: "<html>").in_place("Taiwan", START, END)
    with pytest.raises(ValueError):
        EventFeeds(saved).in_place("Taiwan", date(2023, 1, 1), END)
