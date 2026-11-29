"""Tests for the Upcoming Media Card data on the upcoming sensors."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import FROZEN_TIME, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)


async def test_shows_card_data(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Shows: defaults first, then each episode with name, number and episode name."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    data = hass.states.get("sensor.holyarrs_upcoming_shows").attributes["data"]
    assert data[0] == {
        "title_default": "$title",
        "line1_default": "$number",
        "line2_default": "$episode",
        "line3_default": "$empty",
        "line4_default": "$empty",
        "icon": "mdi:television-classic",
    }
    assert data[1] == {
        "airdate": "2026-12-02T02:00:00Z",
        "title": "Orbit Station",
        "episode": "Docking",
        "number": "S02E03",
        "release": "",
        "runtime": 45,
        "studio": "Northwind",
        "genres": "",
        "rating": "",
        "flag": False,
        # The HolyArrs-only poster needs the API key, so the backdrop stands in.
        "poster": "https://image.tmdb.org/t/p/w780/orbit.jpg",
        "fanart": "https://image.tmdb.org/t/p/w1280/orbit.jpg",
    }
    # An episode without an air time gets its air day.
    assert data[2]["airdate"] == "2026-12-03"
    assert data[2]["title"] == "Quiet Hollow"
    assert len(data) == 3


async def test_movies_and_music_card_data(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Movies show only the title; music shows artist and album."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    movies = hass.states.get("sensor.holyarrs_upcoming_movies").attributes["data"]
    assert movies[0]["title_default"] == "$title"
    assert movies[0]["line1_default"] == "$empty"
    assert [m["title"] for m in movies[1:]] == ["Glass Harbor", "Lantern Road"]
    assert movies[1]["episode"] == ""
    assert movies[1]["number"] == ""
    assert movies[1]["airdate"] == "2026-12-04"
    assert movies[1]["poster"] == "https://image.tmdb.org/t/p/w500/glass.jpg"
    assert movies[1]["flag"] is True

    music = hass.states.get("sensor.holyarrs_upcoming_music").attributes["data"]
    assert music[0]["line1_default"] == "$episode"
    assert music[1]["title"] == "The Example Band"
    assert music[1]["episode"] == "First Light"
