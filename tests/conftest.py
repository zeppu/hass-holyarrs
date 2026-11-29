"""Shared fixtures for HolyArrs tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.holyarrs.const import DOMAIN

URL = "http://holyarrs.local:6262"
API = f"{URL}/api/v1"
API_KEY = "hak_testkey"
FROZEN_TIME = "2026-12-01 12:00:00+00:00"
SAME_DAY = "2026-12-01"  # today at FROZEN_TIME

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> Any:
    """Read a JSON fixture."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from custom_components."""


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A HolyArrs config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="holyarrs.local",
        unique_id=URL,
        data={CONF_URL: URL, CONF_API_KEY: API_KEY, CONF_VERIFY_SSL: True},
    )


def mock_api(
    aioclient_mock: AiohttpClientMocker,
    *,
    me_status: int = 200,
    about_status: int = 200,
    events_status: int = 200,
    update_status: int = 200,
    update: dict[str, Any] | None = None,
    off_media: tuple[str, ...] = (),
    refused_media: tuple[str, ...] = (),
    downloads: dict[str, Any] | None = None,
    needs_decision: dict[str, Any] | None = None,
    needs_decision_status: int = 200,
) -> None:
    """Answer every route the integration calls.

    /calendar refuses a range that starts and ends on the same day, the likely
    reason a real server got only the queue sensor in version 0.1.0.
    """
    aioclient_mock.get(
        f"{API}/auth/me",
        status=me_status,
        json={"id": 1, "name": "owner"} if me_status == 200 else {"error": "no"},
    )
    aioclient_mock.get(
        f"{API}/app/about",
        status=about_status,
        json={"version": "5.15.0"} if about_status == 200 else {"error": "forbidden"},
    )
    if update_status == 200:
        aioclient_mock.get(
            f"{API}/app/update",
            json=update if update is not None else load_fixture("update.json"),
        )
    else:
        aioclient_mock.get(f"{API}/app/update", status=update_status, json={"error": "forbidden"})
    aioclient_mock.post(f"{API}/app/update/install", status=202, json={"phase": "waiting"})
    for media in off_media:
        aioclient_mock.get(
            f"{API}/calendar",
            params={"titles": media},
            status=404,
            json={"error": "This part is off"},
        )
    for media in refused_media:
        aioclient_mock.get(
            f"{API}/calendar",
            params={"titles": media},
            status=400,
            json={"error": "titles must be all, movies or shows"},
        )
    aioclient_mock.get(
        f"{API}/calendar",
        params={"from": SAME_DAY, "to": SAME_DAY},
        status=400,
        json={"error": "Bad dates"},
    )
    aioclient_mock.get(f"{API}/calendar", json=load_fixture("calendar.json"))
    aioclient_mock.get(
        f"{API}/downloads/view",
        json=downloads if downloads is not None else load_fixture("downloads.json"),
    )
    aioclient_mock.get(f"{API}/home", json=load_fixture("home.json"))
    if needs_decision_status == 200:
        aioclient_mock.get(
            f"{API}/needs-decision",
            json=needs_decision
            if needs_decision is not None
            else load_fixture("needs_decision.json"),
        )
    else:
        aioclient_mock.get(
            f"{API}/needs-decision", status=needs_decision_status, json={"error": "refused"}
        )
    if events_status == 200:
        aioclient_mock.get(f"{API}/events", json=load_fixture("events.json"))
    else:
        aioclient_mock.get(f"{API}/events", status=events_status, json={"error": "forbidden"})


async def setup_integration(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add the entry and set it up."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
