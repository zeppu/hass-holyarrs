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

from .api import ArrivedItem, CalendarItem, HolyArrsAuthError, HolyArrsClient, HolyArrsError
from .const import (
    ACTIVE_PHASES,
    CONF_QUEUE_INTERVAL,
    CONF_RECENT_COUNT,
    CONF_RECENT_DAYS,
    CONF_RECENT_LIMIT,
    CONF_UPCOMING_COUNT,
    CONF_UPCOMING_DAYS,
    CONF_UPCOMING_LIMIT,
    DEFAULT_COUNT,
    DEFAULT_QUEUE_INTERVAL,
    DEFAULT_RECENT_DAYS,
    DEFAULT_UPCOMING_DAYS,
    DOWNLOADS_LIMIT,
    LIMIT_COUNT,
    LIMIT_DAYS,
    LOGGER,
    RECENT_INTERVAL,
    UPCOMING_COUNT_WINDOW_DAYS,
    UPCOMING_INTERVAL,
)


@dataclass
class HolyArrsData:
    """What a loaded config entry keeps in runtime_data."""

    client: HolyArrsClient
    queue: QueueCoordinator
    upcoming: UpcomingCoordinator
    recent: RecentCoordinator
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
    """Calendar dates from today (UTC), cut by days ahead or by count."""

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll every 15 minutes."""
        super().__init__(hass, entry, client, "upcoming", UPCOMING_INTERVAL)
        options = entry.options
        self.limit: str = options.get(CONF_UPCOMING_LIMIT, LIMIT_DAYS)
        self.count: int = options.get(CONF_UPCOMING_COUNT, DEFAULT_COUNT)
        # In count mode, look far enough ahead to find the items.
        self.days: int = (
            options.get(CONF_UPCOMING_DAYS, DEFAULT_UPCOMING_DAYS)
            if self.limit == LIMIT_DAYS
            else UPCOMING_COUNT_WINDOW_DAYS
        )

    async def _fetch(self) -> list[CalendarItem]:
        today = dt_util.utcnow().date()
        end = today + timedelta(days=self.days)
        items = await self.client.get_calendar(today, end, "all")
        # The server's `to` may or may not be inclusive: keep [today, end).
        return sorted(
            (item for item in items if today <= item.day < end),
            key=lambda item: item.date,
        )

    def limited(self, kinds: frozenset[str]) -> list[CalendarItem]:
        """The items of these kinds, cut to the configured count in count mode."""
        items = [item for item in self.data if item.kind in kinds]
        return items[: self.count] if self.limit == LIMIT_COUNT else items


class RecentCoordinator(HolyArrsCoordinator[list[ArrivedItem]]):
    """Titles with a new file, newest first, from the Home screen's arrived row."""

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll every 15 minutes."""
        super().__init__(hass, entry, client, "recently added", RECENT_INTERVAL)
        options = entry.options
        self.limit: str = options.get(CONF_RECENT_LIMIT, LIMIT_DAYS)
        self.days: int = options.get(CONF_RECENT_DAYS, DEFAULT_RECENT_DAYS)
        self.count: int = options.get(CONF_RECENT_COUNT, DEFAULT_COUNT)

    async def _fetch(self) -> list[ArrivedItem]:
        return await self.client.get_arrived()

    def limited(self, kinds: frozenset[str]) -> list[ArrivedItem]:
        """The items of these kinds within the last days, or the newest count."""
        items = [item for item in self.data if item.kind in kinds]
        if self.limit == LIMIT_COUNT:
            return items[: self.count]
        since = dt_util.utcnow() - timedelta(days=self.days)
        return [item for item in items if item.at >= since]
