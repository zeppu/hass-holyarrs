"""Tests for setting up and unloading HolyArrs."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.const import DOMAIN

from .conftest import FROZEN_TIME, mock_api, setup_integration

pytestmark = pytest.mark.freeze_time(FROZEN_TIME)


async def test_setup_and_unload(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """All entities are made for a server with every part on."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert mock_config_entry.runtime_data.media == {"shows", "movies", "music"}

    devices = dr.async_entries_for_config_entry(device_registry, mock_config_entry.entry_id)
    assert len(devices) == 1
    assert devices[0].identifiers == {(DOMAIN, mock_config_entry.entry_id)}
    assert devices[0].sw_version == "5.15.0"

    entity_ids = sorted(
        e.entity_id
        for e in er.async_entries_for_config_entry(entity_registry, mock_config_entry.entry_id)
    )
    assert entity_ids == [
        "calendar.holyarrs_movies",
        "calendar.holyarrs_music",
        "calendar.holyarrs_shows",
        "sensor.holyarrs_needs_decision",
        "sensor.holyarrs_queue",
        "sensor.holyarrs_recently_added_movies",
        "sensor.holyarrs_recently_added_music",
        "sensor.holyarrs_recently_added_shows",
        "sensor.holyarrs_upcoming_movies",
        "sensor.holyarrs_upcoming_music",
        "sensor.holyarrs_upcoming_shows",
        "update.holyarrs_server_update",
    ]

    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_media_part_off(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A part that answers 404 gets no entities."""
    mock_api(aioclient_mock, off_media=("music",))
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.runtime_data.media == {"shows", "movies"}
    assert hass.states.get("calendar.holyarrs_music") is None
    assert hass.states.get("sensor.holyarrs_upcoming_music") is None
    assert hass.states.get("calendar.holyarrs_shows") is not None


async def test_media_refused(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A media type the server refuses (400) is skipped with a warning."""
    mock_api(aioclient_mock, refused_media=("music",))
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.runtime_data.media == {"shows", "movies"}
    assert "refused the music calendar" in caplog.text


async def test_media_check_uses_a_real_range(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The setup check never asks for a range starting and ending on one day."""
    mock_api(aioclient_mock)
    await setup_integration(hass, mock_config_entry)
    probes = [
        c[1]
        for c in aioclient_mock.mock_calls
        if c[1].path.endswith("/calendar") and c[1].query.get("titles") != "all"
    ]
    assert {p.query["titles"] for p in probes} == {"shows", "movies", "music"}
    assert all(p.query["from"] < p.query["to"] for p in probes)


async def test_version_forbidden(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """A key without the settings permission still loads, without a version."""
    mock_api(aioclient_mock, about_status=403)
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    devices = dr.async_entries_for_config_entry(device_registry, mock_config_entry.entry_id)
    assert devices[0].sw_version is None


async def test_auth_failed_starts_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A refused key stops setup and asks for a new one."""
    mock_api(aioclient_mock, me_status=401)
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(flow["context"]["source"] == SOURCE_REAUTH for flow in flows)


async def test_server_down_retries(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """An unreachable server is retried later."""
    mock_api(aioclient_mock, me_status=502)
    await setup_integration(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
