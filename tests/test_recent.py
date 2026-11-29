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

from .conftest import API, API_KEY, FROZEN_TIME, URL, load_fixture, mock_api, setup_integration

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
    # Like upcoming: show, episode, episode name; one entry per show with the
    # episodes of its older imports counted in "more".
    assert shows.attributes["items"] == [
        {
            "show": "Orbit Station",
            "episode": "S02E03",
            "title": "Docking",
            "added": "2026-11-30T08:00:00.123456+00:00",
            "more": 2,
        },
        {
            "show": "Quiet Hollow",
            "episode": "S01E01-E08",
            "title": "",
            "added": "2026-11-27T10:00:00+00:00",
            "more": 0,
        },
    ]

    movies = hass.states.get("sensor.holyarrs_recently_added_movies")
    # Lantern Road was imported 11 days ago; the event without a title is skipped.
    assert movies.state == "1"
    assert movies.attributes["items"] == [
        {"title": "Glass Harbor", "year": 2026, "added": "2026-11-30T09:02:03.766978+00:00"}
    ]

    music = hass.states.get("sensor.holyarrs_recently_added_music")
    assert music.state == "1"
    assert music.attributes["items"][0]["title"] == "The Example Band"


async def test_recent_without_events_permission(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A key that cannot read events still lists the arrived titles, without episodes."""
    mock_api(aioclient_mock, events_status=403)
    await setup_integration(hass, mock_config_entry)

    shows = hass.states.get("sensor.holyarrs_recently_added_shows")
    assert [i["show"] for i in shows.attributes["items"]] == ["Orbit Station", "Quiet Hollow"]
    assert shows.attributes["items"][0]["episode"] == ""


async def test_recent_card_data(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Shows: name, episode number and name, +N more; key-only posters left out."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    data = hass.states.get("sensor.holyarrs_recently_added_shows").attributes["data"]
    assert data[0]["title_default"] == "$title"
    assert data[0]["line1_default"] == "$number"
    assert data[0]["line2_default"] == "$episode"
    assert data[0]["line3_default"] == "$studio"
    assert data[1] == {
        "airdate": "2026-11-30T08:00:00Z",
        "title": "Orbit Station",
        "episode": "Docking",
        "number": "S02E03",
        "release": "",
        "runtime": "",
        "studio": "+2 more",
        "genres": "",
        "rating": "",
        "flag": True,
        "poster": "https://image.tmdb.org/t/p/w500/orbit-poster.jpg",
        "fanart": "https://image.tmdb.org/t/p/w1280/orbit.jpg",
    }

    movies = hass.states.get("sensor.holyarrs_recently_added_movies").attributes["data"]
    # The key-only poster is replaced by the backdrop at a smaller size.
    assert movies[1]["poster"] == "https://image.tmdb.org/t/p/w780/glass.jpg"
    assert movies[1]["fanart"] == "https://image.tmdb.org/t/p/w1280/glass.jpg"
    assert movies[1]["number"] == ""

    music = hass.states.get("sensor.holyarrs_recently_added_music").attributes["data"]
    assert music[0]["line1_default"] == "$empty"


async def test_recent_title_not_in_arrived(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A title missing from the arrived row is looked up once for its kind and pictures."""
    events = load_fixture("events.json")
    events["events"][:0] = [
        {  # an album, which the code-less guess would call a movie
            "At": "2026-11-30T10:00:00Z",
            "Kind": "import_done",
            "TitleID": 40,
            "title_name": "Second Band",
        },
        {"At": "2026-11-30T09:30:00Z", "Kind": "import_done", "TitleID": 41, "title_name": "Gone"},
        {  # outside the 7 days: not looked up
            "At": "2026-11-01T10:00:00Z",
            "Kind": "import_done",
            "TitleID": 42,
            "title_name": "Old",
        },
    ]
    aioclient_mock.get(f"{API}/events", json=events)
    aioclient_mock.get(
        f"{API}/titles/40",
        json={
            "id": 40,
            "kind": "artist",
            "name": "Second Band",
            "artwork": ["/api/v1/artwork/feedface.jpg"],
            "backdrop": "https://image.tmdb.org/t/p/w1280/band.jpg",
        },
    )
    aioclient_mock.get(f"{API}/titles/41", status=404, json={"error": "not found"})
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    music = hass.states.get("sensor.holyarrs_recently_added_music").attributes["data"]
    assert music[1]["title"] == "Second Band"
    assert music[1]["poster"] == "https://image.tmdb.org/t/p/w780/band.jpg"
    assert music[1]["fanart"] == "https://image.tmdb.org/t/p/w1280/band.jpg"

    # A title that cannot be looked up keeps the guess and has no pictures.
    movies = hass.states.get("sensor.holyarrs_recently_added_movies").attributes["data"]
    assert movies[1]["title"] == "Gone"
    assert movies[1]["poster"] == movies[1]["fanart"] == ""

    lookups = [c[1].path for c in aioclient_mock.mock_calls if "/titles/" in c[1].path]
    assert sorted(lookups) == ["/api/v1/titles/40", "/api/v1/titles/41"]

    # The next refresh uses the cached lookups.
    coordinator = mock_config_entry.runtime_data.recent
    await coordinator.async_refresh()
    again = [c[1].path for c in aioclient_mock.mock_calls if "/titles/" in c[1].path]
    assert len(again) == 2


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
    assert [i["show"] for i in shows.attributes["items"]] == [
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
