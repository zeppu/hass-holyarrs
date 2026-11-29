"""Tests for the HolyArrs calendars."""

from __future__ import annotations

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import API, FROZEN_TIME, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)


async def _get_events(hass: HomeAssistant, entity_id: str) -> list[dict]:
    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {"start_date_time": "2026-12-01T00:00:00", "end_date_time": "2026-12-10T00:00:00"},
        target={"entity_id": entity_id},
        blocking=True,
        return_response=True,
    )
    return response[entity_id]["events"]


async def test_calendar_states(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Each calendar shows its next event."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    shows = hass.states.get("calendar.holyarrs_shows")
    assert shows.state == "off"
    assert shows.attributes["message"] == "Orbit Station – S02E03 – Docking"
    assert shows.attributes["all_day"] is False

    movies = hass.states.get("calendar.holyarrs_movies")
    assert movies.attributes["message"] == "Paper Moon Rising (Cinema)"
    assert movies.attributes["all_day"] is True

    music = hass.states.get("calendar.holyarrs_music")
    assert music.attributes["message"] == "The Example Band – First Light"


async def test_get_events(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Events come from the server, filtered to the calendar's kinds and range."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    shows = await _get_events(hass, "calendar.holyarrs_shows")
    assert [e["summary"] for e in shows] == [
        "Orbit Station – S02E03 – Docking",
        "Quiet Hollow – S01E01 – Pilot",
    ]
    # Test time zone is US/Pacific: 02:00 UTC is 18:00 the day before.
    assert shows[0]["start"] == "2026-12-01T18:00:00-08:00"
    assert shows[0]["end"] == "2026-12-01T18:45:00-08:00"
    assert shows[0]["description"] == "Northwind"
    assert shows[1]["start"] == "2026-12-03"
    assert shows[1]["end"] == "2026-12-04"

    movies = await _get_events(hass, "calendar.holyarrs_movies")
    assert [e["summary"] for e in movies] == [
        "Paper Moon Rising (Cinema)",
        "Glass Harbor (Digital)",
        "Lantern Road (Physical)",
    ]

    calls = [
        c[1]
        for c in aioclient_mock.mock_calls
        if c[1].path.endswith("/calendar") and c[1].query.get("titles") == "movies"
    ]
    assert calls[-1].query["from"] == "2026-11-30"
    assert calls[-1].query["to"] == "2026-12-11"


async def test_get_events_error(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A failed read is reported, not swallowed."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/calendar", exc=aiohttp.ClientError())
    with pytest.raises(HomeAssistantError):
        await _get_events(hass, "calendar.holyarrs_shows")
