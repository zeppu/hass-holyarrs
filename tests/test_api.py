"""Tests for the pieces of the API client that need no Home Assistant."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from custom_components.holyarrs.api import CalendarItem, normalize_url


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("http://host:6262", "http://host:6262"),
        ("http://host:6262/", "http://host:6262"),
        (" http://host:6262/api/v1/ ", "http://host:6262"),
        ("https://example.com/holyarrs/", "https://example.com/holyarrs"),
        ("https://example.com/holyarrs/api/v1", "https://example.com/holyarrs"),
        ("http://host:6262/?x=1#y", "http://host:6262"),
    ],
)
def test_normalize_url(given: str, expected: str) -> None:
    """Addresses are cleaned to the server root."""
    assert normalize_url(given) == expected


@pytest.mark.parametrize("bad", ["host:6262", "ftp://host", "http://", ""])
def test_normalize_url_rejects(bad: str) -> None:
    """Only http(s) addresses with a host are accepted."""
    with pytest.raises(ValueError):
        normalize_url(bad)


def test_calendar_item_uses_air_day() -> None:
    """An episode's day is where it airs, not its UTC date."""
    item = CalendarItem.from_json(
        {
            "kind": "episode",
            "name": "X",
            "date": "2026-12-02T02:00:00Z",
            "air_day": "2026-12-01",
            "timed": True,
        }
    )
    assert item.day == date(2026, 12, 1)
    assert item.date == datetime(2026, 12, 2, 2, tzinfo=UTC)


def test_calendar_item_offset_and_bare_date() -> None:
    """Offsets are converted to UTC; a bare date is midnight UTC."""
    item = CalendarItem.from_json(
        {"kind": "digital", "name": "M", "date": "2026-12-04T01:00:00+02:00"}
    )
    assert item.day == date(2026, 12, 3)
    item = CalendarItem.from_json({"kind": "album", "name": "A", "date": "2026-12-05"})
    assert item.date == datetime(2026, 12, 5, tzinfo=UTC)
