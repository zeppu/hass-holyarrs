"""Data update coordinators for HolyArrs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import CalendarItem, HolyArrsAuthError, HolyArrsClient, HolyArrsError
from .const import (
    ACTIVE_PHASES,
    CONF_QUEUE_INTERVAL,
    CONF_UPCOMING_DAYS,
    DEFAULT_QUEUE_INTERVAL,
    DEFAULT_UPCOMING_DAYS,
    DOWNLOADS_LIMIT,
    LOGGER,
    UPCOMING_INTERVAL,
)


@dataclass
class HolyArrsData:
    """What a loaded config entry keeps in runtime_data."""

    client: HolyArrsClient
    queue: QueueCoordinator
    upcoming: UpcomingCoordinator
    media: frozenset[str]
    version: str | None


type HolyArrsConfigEntry = ConfigEntry[HolyArrsData]


class HolyArrsCoordinator[T](DataUpdateCoordinator[T]):
    """Shared error handling for HolyArrs coordinators."""

    config_entry: HolyArrsConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HolyArrsConfigEntry,
        client: HolyArrsClient,
        name: str,
        update_interval: timedelta,
    ) -> None:
        """Set up the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"HolyArrs {name}",
            update_interval=update_interval,
        )
        self.client = client

    async def _async_update_data(self) -> T:
        try:
            return await self._fetch()
        except HolyArrsAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except HolyArrsError as err:
            raise UpdateFailed(str(err)) from err

    async def _fetch(self) -> T:
        raise NotImplementedError


class QueueCoordinator(HolyArrsCoordinator[list[dict[str, Any]]]):
    """Downloads still in the queue."""

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll at the interval from the options."""
        seconds = entry.options.get(CONF_QUEUE_INTERVAL, DEFAULT_QUEUE_INTERVAL)
        super().__init__(hass, entry, client, "queue", timedelta(seconds=seconds))

    async def _fetch(self) -> list[dict[str, Any]]:
        downloads = await self.client.get_downloads(DOWNLOADS_LIMIT)
        return [d for d in downloads if d.get("phase") in ACTIVE_PHASES]


class UpcomingCoordinator(HolyArrsCoordinator[list[CalendarItem]]):
    """Calendar dates from today (UTC) for the configured number of days."""

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll every 15 minutes."""
        super().__init__(hass, entry, client, "upcoming", UPCOMING_INTERVAL)
        self.days: int = entry.options.get(CONF_UPCOMING_DAYS, DEFAULT_UPCOMING_DAYS)

    async def _fetch(self) -> list[CalendarItem]:
        today = dt_util.utcnow().date()
        end = today + timedelta(days=self.days)
        items = await self.client.get_calendar(today, end, "all")
        # The server's `to` may or may not be inclusive: keep [today, end).
        return sorted(
            (item for item in items if today <= item.day < end),
            key=lambda item: item.date,
        )
