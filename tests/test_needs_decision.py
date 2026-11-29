"""Tests for the needs decision sensor."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.diagnostics import async_get_config_entry_diagnostics

from .conftest import FROZEN_TIME, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)

ENTITY = "sensor.holyarrs_needs_decision"


async def test_needs_decision_sensor(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The state is the server's count; entries without a title or time are skipped."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(ENTITY)
    assert state.state == "3"
    assert state.attributes["items"] == [
        {
            "title": "Glass Harbor",
            "kind": "movie",
            "year": 2026,
            "why": "ran out of releases",
            "reason": "Every release was tried and none worked",
            "since": "2026-11-30T09:02:03.766978+00:00",
        },
        {
            "title": "Orbit Station",
            "kind": "show",
            "episode": "S02E03",
            "year": 2025,
            "why": "conflict",
            "reason": "Two releases disagree about the episode",
            "since": "2026-11-29T18:30:00+00:00",
        },
        {
            "title": "The Example Band",
            "kind": "artist",
            "album": "First Light",
            "year": None,
            "why": "not sent",
            "reason": "The downloader did not take it",
            "since": "2026-11-28T07:00:00+00:00",
        },
    ]


async def test_needs_decision_empty(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """An empty list is a count of zero."""
    mock_api(aioclient_mock, needs_decision={"count": 0, "items": []})
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(ENTITY)
    assert state.state == "0"
    assert state.attributes["items"] == []


@pytest.mark.parametrize("status", [403, 404])
async def test_needs_decision_refused(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    status: int,
) -> None:
    """Without the permission, or with the part off, setup works and no sensor appears."""
    mock_api(aioclient_mock, needs_decision_status=status)
    await setup_integration(hass, mock_config_entry)

    assert hass.states.get(ENTITY) is None
    assert hass.states.get("sensor.holyarrs_queue") is not None
    diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diag["needs_decision"] == {"available": False, "count": 0}


async def test_needs_decision_diagnostics(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Diagnostics count the items."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diag["needs_decision"] == {"available": True, "count": 3}
