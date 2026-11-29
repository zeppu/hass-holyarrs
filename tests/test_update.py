"""Tests for the HolyArrs update entity."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.update import DOMAIN as UPDATE_DOMAIN, SERVICE_INSTALL
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.const import UPDATE_INTERVAL

from .conftest import API, FROZEN_TIME, load_fixture, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)

ENTITY = "update.holyarrs_server_update"


def _calls(aioclient_mock: AiohttpClientMocker, method: str, suffix: str) -> int:
    return sum(
        1 for c in aioclient_mock.mock_calls if c[0] == method and str(c[1]).endswith(suffix)
    )


async def test_update_available(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A newer release shows as on, with both versions and the release page."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(ENTITY)
    assert state is not None
    assert state.state == STATE_ON
    assert state.attributes["installed_version"] == "5.15.0"
    assert state.attributes["latest_version"] == "5.16.0"
    assert (
        state.attributes["release_url"]
        == "https://github.com/HolyArrs/HolyArrs/releases/tag/5.16.0"
    )


async def test_up_to_date(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Nothing newer, or no release published, shows as off."""
    update = {**load_fixture("update.json"), "newer": False, "latest": "5.15.0"}
    del update["link"]
    mock_api(aioclient_mock, update=update)
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(ENTITY)
    assert state is not None
    assert state.state == STATE_OFF
    assert state.attributes["latest_version"] == "5.15.0"
    assert state.attributes["release_url"] is None


async def test_no_release_published(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """With no release yet the latest version falls back to the installed one."""
    mock_api(
        aioclient_mock,
        update={"on": True, "version": "5.15.0", "no_release": True, "newer": False},
    )
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(ENTITY)
    assert state is not None
    assert state.state == STATE_OFF
    assert state.attributes["latest_version"] == "5.15.0"


async def test_install(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The install action POSTs to the install route."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)
    assert _calls(aioclient_mock, "POST", "/app/update/install") == 0

    await hass.services.async_call(
        UPDATE_DOMAIN, SERVICE_INSTALL, {ATTR_ENTITY_ID: ENTITY}, blocking=True
    )
    assert _calls(aioclient_mock, "POST", "/app/update/install") == 1


async def test_install_refused(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A refused install raises an error for the user."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{API}/app/update/install", status=403, json={"error": "needs the users permission"}
    )

    with pytest.raises(HomeAssistantError, match="users permission"):
        await hass.services.async_call(
            UPDATE_DOMAIN, SERVICE_INSTALL, {ATTR_ENTITY_ID: ENTITY}, blocking=True
        )


async def test_polls_state_never_checks(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Each poll reads GET /app/update and never POSTs /check."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)
    before = _calls(aioclient_mock, "GET", "/app/update")

    async_fire_time_changed(hass, dt_util.utcnow() + UPDATE_INTERVAL + timedelta(seconds=5))
    await hass.async_block_till_done()

    assert _calls(aioclient_mock, "GET", "/app/update") == before + 1
    assert not [c for c in aioclient_mock.mock_calls if c[0] == "POST"]


async def test_key_cannot_read_update(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without manage_library there is no update entity, and setup still works."""
    mock_api(aioclient_mock, update_status=403)
    await setup_integration(hass, mock_config_entry)

    assert mock_config_entry.runtime_data.update is None
    assert hass.states.get(ENTITY) is None
    assert hass.states.get("sensor.holyarrs_queue") is not None
