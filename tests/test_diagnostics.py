"""Tests for HolyArrs diagnostics."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.diagnostics import async_get_config_entry_diagnostics

from .conftest import FROZEN_TIME, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)


async def test_diagnostics(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The key and address are redacted."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diag["entry"]["data"] == {
        "url": "**REDACTED**",
        "api_key": "**REDACTED**",
        "verify_ssl": True,
    }
    assert diag["server"] == {"version": "5.15.0", "media": ["movies", "music", "shows"]}
    assert diag["queue"]["count"] == 3
    assert diag["queue"]["phases"] == {"downloading": 1, "waiting_to_import": 1, "paused": 1}
    assert diag["upcoming"]["kinds"] == {
        "episode": 2,
        "cinema": 1,
        "digital": 1,
        "physical": 1,
        "album": 1,
    }
    assert diag["recent"]["limit"] == "days"
    assert diag["recent"]["events"] == 7
    assert diag["update"] == {"enabled": True, "last_update_success": True, "newer": True}
