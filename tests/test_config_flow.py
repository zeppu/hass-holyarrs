"""Tests for the HolyArrs config, reauth and options flows."""

from __future__ import annotations

from unittest.mock import patch

import aiohttp
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.const import (
    CONF_QUEUE_INTERVAL,
    CONF_RECENT_COUNT,
    CONF_RECENT_DAYS,
    CONF_RECENT_LIMIT,
    CONF_UPCOMING_COUNT,
    CONF_UPCOMING_DAYS,
    CONF_UPCOMING_LIMIT,
    DOMAIN,
)

from .conftest import API, API_KEY, URL, mock_api

USER_INPUT = {CONF_URL: URL, CONF_API_KEY: API_KEY, CONF_VERIFY_SSL: True}


@pytest.fixture(autouse=True)
def skip_setup():
    """Don't set the entry up after the flow creates it."""
    with patch("custom_components.holyarrs.async_setup_entry", return_value=True):
        yield


async def test_user_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A good address and key create an entry; the address is cleaned up."""
    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_URL: f"{URL}/api/v1/"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "holyarrs.local"
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == URL

    _, _, _, headers = aioclient_mock.mock_calls[0]
    assert headers["X-Api-Key"] == API_KEY


async def test_user_flow_url_base(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A URL base is kept."""
    aioclient_mock.get("https://example.com/holyarrs/api/v1/auth/me", json={"id": 1})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_URL: "https://example.com/holyarrs/"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_URL] == "https://example.com/holyarrs"


@pytest.mark.parametrize(
    ("mock_kwargs", "error"),
    [
        ({"status": 401, "json": {"error": "bad key"}}, "invalid_auth"),
        ({"status": 403, "json": {"error": "no scope"}}, "invalid_auth"),
        ({"exc": aiohttp.ClientError()}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"status": 500, "json": {"error": "boom"}}, "cannot_connect"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict,
    error: str,
) -> None:
    """Errors are shown, and the flow recovers."""
    aioclient_mock.get(f"{API}/auth/me", **mock_kwargs)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_unknown_error(hass: HomeAssistant) -> None:
    """An unexpected exception shows unknown."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with patch(
        "custom_components.holyarrs.config_flow.HolyArrsClient.get_me",
        side_effect=RuntimeError,
    ):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "unknown"}


async def test_user_flow_invalid_url(hass: HomeAssistant) -> None:
    """An address without http(s) is refused."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_URL: "holyarrs.local:6262"}
    )
    assert result["errors"] == {CONF_URL: "invalid_url"}


async def test_user_flow_already_configured(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The same server cannot be added twice."""
    mock_config_entry.add_to_hass(hass)
    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_URL: f"{URL}/"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_flow(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A new key replaces the refused one."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    aioclient_mock.get(f"{API}/auth/me", status=401, json={"error": "bad key"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "hak_wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "hak_new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_API_KEY] == "hak_new"


async def test_options_flow(hass: HomeAssistant, mock_config_entry: MockConfigEntry) -> None:
    """Each menu page saves its own options and keeps the others."""
    mock_config_entry.add_to_hass(hass)

    async def change(page: str, values: dict) -> None:
        result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
        assert result["type"] is FlowResultType.MENU
        assert result["menu_options"] == ["queue", "upcoming", "recent"]
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": page}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == page
        result = await hass.config_entries.options.async_configure(result["flow_id"], values)
        assert result["type"] is FlowResultType.CREATE_ENTRY

    await change("queue", {CONF_QUEUE_INTERVAL: 120.0})
    await change(
        "upcoming",
        {CONF_UPCOMING_LIMIT: "count", CONF_UPCOMING_DAYS: 14.0, CONF_UPCOMING_COUNT: 5.0},
    )
    await change(
        "recent", {CONF_RECENT_LIMIT: "days", CONF_RECENT_DAYS: 3.0, CONF_RECENT_COUNT: 20.0}
    )
    assert mock_config_entry.options == {
        CONF_QUEUE_INTERVAL: 120,
        CONF_UPCOMING_LIMIT: "count",
        CONF_UPCOMING_DAYS: 14,
        CONF_UPCOMING_COUNT: 5,
        CONF_RECENT_LIMIT: "days",
        CONF_RECENT_DAYS: 3,
        CONF_RECENT_COUNT: 20,
    }
