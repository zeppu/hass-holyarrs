"""Tests for the HolyArrs sensors."""

from __future__ import annotations

from datetime import timedelta

import aiohttp
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import API, FROZEN_TIME, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)


async def test_queue_sensor(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Only active downloads count; each one is listed."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get("sensor.holyarrs_queue")
    assert state.state == "3"
    assert state.attributes["unit_of_measurement"] == "downloads"
    downloads = state.attributes["downloads"]
    assert [d["phase"] for d in downloads] == ["downloading", "waiting_to_import", "paused"]
    assert downloads[0] == {
        "name": "Orbit.Station.S02E01.1080p.WEB",
        "title": "Orbit Station",
        "kind": "show",
        "covers": "S02E01",
        "phase": "downloading",
        "progress": 42.5,
        "eta": 600,
        "size": 2147483648,
        "downloader": "qBittorrent",
    }
    assert downloads[2]["covers"] == "First Light"

    view_calls = [c for c in aioclient_mock.mock_calls if c[1].path.endswith("/downloads/view")]
    assert view_calls[0][1].query["limit"] == "500"


async def test_upcoming_sensors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Counts per media type within the window; cinema dates left out."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    shows = hass.states.get("sensor.holyarrs_upcoming_shows")
    assert shows.state == "2"
    assert shows.attributes["unit_of_measurement"] == "episodes"
    assert shows.attributes["days"] == 7
    assert shows.attributes["items"][0] == {
        "show": "Orbit Station",
        "episode": "S02E03",
        "title": "Docking",
        "airs": "2026-12-02T02:00:00+00:00",
        "network": "Northwind",
    }
    assert shows.attributes["items"][1]["airs"] == "2026-12-03"

    movies = hass.states.get("sensor.holyarrs_upcoming_movies")
    assert movies.state == "2"
    assert [m["title"] for m in movies.attributes["items"]] == ["Glass Harbor", "Lantern Road"]
    assert movies.attributes["items"][0]["release"] == "digital"

    music = hass.states.get("sensor.holyarrs_upcoming_music")
    assert music.state == "1"
    assert music.attributes["items"] == [
        {
            "artist": "The Example Band",
            "album": "First Light",
            "type": "album",
            "released": "2026-12-05",
        }
    ]

    calls = [
        c[1]
        for c in aioclient_mock.mock_calls
        if c[1].path.endswith("/calendar") and c[1].query.get("titles") == "all"
    ]
    assert calls[0].query["from"] == "2026-12-01"
    assert calls[0].query["to"] == "2026-12-08"


async def test_queue_unavailable_on_error(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The queue sensor goes unavailable when the server stops answering."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/downloads/view", exc=aiohttp.ClientError())
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get("sensor.holyarrs_queue").state == STATE_UNAVAILABLE


async def test_auth_error_during_update_starts_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A key revoked after setup asks for a new one."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/downloads/view", status=401, json={"error": "revoked"})
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    flows = hass.config_entries.flow.async_progress()
    assert any(flow["context"]["source"] == "reauth" for flow in flows)
