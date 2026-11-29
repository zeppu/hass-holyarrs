"""The HolyArrs integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import (
    HolyArrsAuthError,
    HolyArrsClient,
    HolyArrsError,
    HolyArrsForbiddenError,
    HolyArrsNotFoundError,
    HolyArrsResponseError,
)
from .const import LOGGER, MEDIA_TYPES
from .coordinator import (
    HolyArrsConfigEntry,
    HolyArrsData,
    NeedsDecisionCoordinator,
    QueueCoordinator,
    RecentCoordinator,
    UpcomingCoordinator,
    UpdateCoordinator,
)

PLATFORMS: list[Platform] = [Platform.CALENDAR, Platform.SENSOR, Platform.UPDATE]


async def async_setup_entry(hass: HomeAssistant, entry: HolyArrsConfigEntry) -> bool:
    """Set up HolyArrs from a config entry."""
    session = async_get_clientsession(hass, verify_ssl=entry.data[CONF_VERIFY_SSL])
    client = HolyArrsClient(session, entry.data[CONF_URL], entry.data[CONF_API_KEY])

    try:
        await client.get_me()
        media = await _probe_media(client)
    except HolyArrsAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except HolyArrsError as err:
        raise ConfigEntryNotReady(str(err)) from err

    version: str | None = None
    try:
        version = (await client.get_about()).get("version")
    except HolyArrsError as err:
        # /app/about needs the settings permission; the version is optional.
        LOGGER.debug("No server version: %s", err)

    queue = QueueCoordinator(hass, entry, client)
    upcoming = UpcomingCoordinator(hass, entry, client)
    recent = RecentCoordinator(hass, entry, client)
    await queue.async_config_entry_first_refresh()
    await upcoming.async_config_entry_first_refresh()
    await recent.async_config_entry_first_refresh()
    decisions = NeedsDecisionCoordinator(hass, entry, client)
    await decisions.async_config_entry_first_refresh()

    update: UpdateCoordinator | None = None
    try:
        await client.get_update()
    except HolyArrsForbiddenError:
        LOGGER.info("The API key cannot read the update state (manage_library); no update entity")
    except HolyArrsNotFoundError:
        LOGGER.info("This HolyArrs has no update check; no update entity")
    else:
        update = UpdateCoordinator(hass, entry, client)
        await update.async_config_entry_first_refresh()

    entry.runtime_data = HolyArrsData(
        client=client,
        queue=queue,
        upcoming=upcoming,
        recent=recent,
        media=media,
        version=version,
        decisions=decisions if decisions.data is not None else None,
        update=update,
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HolyArrsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: HolyArrsConfigEntry) -> None:
    """Reload so new intervals and windows take effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _probe_media(client: HolyArrsClient) -> frozenset[str]:
    """Find which media types the server answers for (a part can be off)."""
    today = dt_util.utcnow().date()
    # Ask for a two-day range: a range starting and ending today can be refused.
    tomorrow = today + timedelta(days=1)
    found: set[str] = set()
    for media in MEDIA_TYPES:
        try:
            await client.get_calendar(today, tomorrow, media)
        except HolyArrsNotFoundError:
            LOGGER.info("HolyArrs %s is switched off; skipping its entities", media)
        except HolyArrsResponseError as err:
            if err.status != 400:
                raise
            LOGGER.warning(
                "HolyArrs refused the %s calendar, skipping its entities: %s", media, err
            )
        else:
            found.add(media)
    return frozenset(found)
