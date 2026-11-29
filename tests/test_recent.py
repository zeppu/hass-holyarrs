"""Tests for the recently added sensors and the count/days limits."""

from __future__ import annotations

from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.const import (
    CONF_RECENT_COUNT,
    CONF_RECENT_LIMIT,
    CONF_UPCOMING_COUNT,
    CONF_UPCOMING_LIMIT,
    DOMAIN,
)

from .conftest import API_KEY, FROZEN_TIME, URL, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)


async def test_recent_sensors_by_days(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """By default, titles that arrived in the last 7 days, newest first."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    shows = hass.states.get("sensor.holyarrs_recently_added_shows")
    assert shows.state == "2"
    assert shows.attributes["unit_of_measurement"] == "shows"
    assert shows.attributes["items"] == [
        {
            "title": "Orbit Station",
            "year": 2024,
            "season": 2,
            "added": "2026-11-30T08:00:00.123000+00:00",
        },
        {"title": "Quiet Hollow", "year": 2026, "season": 1, "added": "2026-11-27T10:00:00+00:00"},
    ]

    movies = hass.states.get("sensor.holyarrs_recently_added_movies")
    # Lantern Road arrived 11 days ago; the card without a time is skipped.
    assert movies.state == "1"
    assert movies.attributes["items"][0]["title"] == "Glass Harbor"
    # Nine fraction digits are read.
    assert movies.attributes["items"][0]["added"] == "2026-11-30T09:02:03.766978+00:00"

    music = hass.states.get("sensor.holyarrs_recently_added_music")
    assert music.state == "1"
    assert music.attributes["items"][0]["title"] == "The Example Band"


async def test_recent_card_data(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Shows: name and the new season; all flagged; key-only posters left out."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    data = hass.states.get("sensor.holyarrs_recently_added_shows").attributes["data"]
    assert data[0]["title_default"] == "$title"
    assert data[0]["line1_default"] == "$number"
    assert data[0]["line2_default"] == "$empty"
    assert data[1] == {
        "airdate": "2026-11-30T08:00:00Z",
        "title": "Orbit Station",
        "episode": "",
        "number": "Season 2",
        "release": "",
        "runtime": "",
        "studio": "",
        "genres": "",
        "rating": "",
        "flag": True,
        "poster": "https://image.tmdb.org/t/p/w500/orbit-poster.jpg",
        "fanart": "https://image.tmdb.org/t/p/w1280/orbit.jpg",
    }

    movies = hass.states.get("sensor.holyarrs_recently_added_movies").attributes["data"]
    assert movies[1]["poster"] == ""
    assert movies[1]["number"] == ""

    music = hass.states.get("sensor.holyarrs_recently_added_music").attributes["data"]
    assert music[0]["line1_default"] == "$empty"


async def test_recent_by_count(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """In count mode, the newest titles regardless of age."""
    entry = _entry_with({CONF_RECENT_LIMIT: "count", CONF_RECENT_COUNT: 3})
    mock_api(aioclient_mock)
    await setup_integration(hass, entry)

    shows = hass.states.get("sensor.holyarrs_recently_added_shows")
    assert shows.state == "3"
    assert [i["title"] for i in shows.attributes["items"]] == [
        "Orbit Station",
        "Quiet Hollow",
        "Far Away",
    ]
    assert hass.states.get("sensor.holyarrs_recently_added_movies").state == "2"


async def test_upcoming_by_count(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """In count mode, the next items within 60 days."""
    entry = _entry_with({CONF_UPCOMING_LIMIT: "count", CONF_UPCOMING_COUNT: 1})
    mock_api(aioclient_mock)
    await setup_integration(hass, entry)

    shows = hass.states.get("sensor.holyarrs_upcoming_shows")
    assert shows.state == "1"
    assert shows.attributes["items"][0]["show"] == "Orbit Station"
    assert len(shows.attributes["data"]) == 2

    calls = [
        c[1]
        for c in aioclient_mock.mock_calls
        if c[1].path.endswith("/calendar") and c[1].query.get("titles") == "all"
    ]
    assert calls[0].query["to"] == "2027-01-30"


def _entry_with(options: dict) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="holyarrs.local",
        unique_id=URL,
        data={CONF_URL: URL, CONF_API_KEY: API_KEY, CONF_VERIFY_SSL: True},
        options=options,
    )
