"""Data update coordinators for HolyArrs."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    ArrivedItem,
    CalendarItem,
    DecisionItem,
    HolyArrsAuthError,
    HolyArrsClient,
    HolyArrsError,
    HolyArrsForbiddenError,
    HolyArrsNotFoundError,
    ImportEvent,
    RecentItem,
    UpdateInfo,
)
from .const import (
    ACTIVE_PHASES,
    CONF_QUEUE_INTERVAL,
    CONF_RECENT_COUNT,
    CONF_RECENT_DAYS,
    CONF_RECENT_LIMIT,
    CONF_UPCOMING_COUNT,
    CONF_UPCOMING_DAYS,
    CONF_UPCOMING_LIMIT,
    DECISION_INTERVAL,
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
    UPDATE_INTERVAL,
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
    decisions: NeedsDecisionCoordinator | None = None
    # None when the key cannot read the update state (needs manage_library).
    update: UpdateCoordinator | None = None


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


class UpdateCoordinator(HolyArrsCoordinator[UpdateInfo]):
    """Poll the saved update state every 15 minutes (never asks the release feed)."""

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll on a fixed interval."""
        super().__init__(hass, entry, client, "update", UPDATE_INTERVAL)

    async def _fetch(self) -> UpdateInfo:
        return await self.client.get_update()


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


@dataclass
class RecentData:
    """Import events, and the Home screen cards that carry names and pictures."""

    events: list[ImportEvent]
    cards: dict[int, ArrivedItem]


class RecentCoordinator(HolyArrsCoordinator[RecentData]):
    """Titles with new files, from import events joined with the Home arrived row."""

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll every 15 minutes."""
        super().__init__(hass, entry, client, "recently added", RECENT_INTERVAL)
        options = entry.options
        self.limit: str = options.get(CONF_RECENT_LIMIT, LIMIT_DAYS)
        self.days: int = options.get(CONF_RECENT_DAYS, DEFAULT_RECENT_DAYS)
        self.count: int = options.get(CONF_RECENT_COUNT, DEFAULT_COUNT)
        # Titles looked up because they are not in the arrived row (None: no such title).
        self._titles: dict[int, dict[str, Any] | None] = {}

    async def _fetch(self) -> RecentData:
        arrived = await self.client.get_arrived()
        cards = {card.title_id: card for card in arrived if card.title_id is not None}
        try:
            events = await self.client.get_import_events()
        except HolyArrsForbiddenError:
            # The key may lack manage_library: fall back to one event per arrived title.
            LOGGER.warning(
                "The API key cannot read events (manage_library); "
                "recently added shows will not name episodes"
            )
            events = [
                ImportEvent(card.title_id, card.name, "", "", 1, card.at) for card in cards.values()
            ]
        await self._add_missing_titles(events, cards)
        return RecentData(events, cards)

    async def _add_missing_titles(
        self, events: list[ImportEvent], cards: dict[int, ArrivedItem]
    ) -> None:
        """Look up titles that could be listed but are not in the arrived row.

        The arrived row holds only some titles, so without this a newer import
        could get no pictures and a guessed kind. Each title is fetched once.
        """
        wanted: dict[int, ImportEvent] = {}
        since = dt_util.utcnow() - timedelta(days=self.days)
        for event in events:  # newest first
            if self.limit == LIMIT_DAYS and event.at < since:
                break
            if event.title_id not in cards:
                wanted.setdefault(event.title_id, event)
            # Count mode: enough titles for each media type to fill its count.
            if self.limit == LIMIT_COUNT and len(wanted) >= 3 * self.count:
                break
        for title_id, event in wanted.items():
            if title_id not in self._titles:
                try:
                    self._titles[title_id] = await self.client.get_title(title_id)
                except (HolyArrsForbiddenError, HolyArrsNotFoundError):
                    self._titles[title_id] = None
                except HolyArrsAuthError:
                    raise
                except HolyArrsError as err:
                    LOGGER.debug("Could not look up title %s: %s", title_id, err)
                    continue  # try again next time
            if (title := self._titles[title_id]) is not None:
                try:
                    cards[title_id] = ArrivedItem.from_title(title, event.at)
                except (KeyError, TypeError):
                    continue
        self._titles = {tid: t for tid, t in self._titles.items() if tid in wanted}

    def limited(self, kinds: frozenset[str]) -> list[RecentItem]:
        """One entry per title, newest first: within the last days, or the newest count."""
        events = self.data.events
        if self.limit == LIMIT_DAYS:
            since = dt_util.utcnow() - timedelta(days=self.days)
            events = [event for event in events if event.at >= since]
        items: dict[int, RecentItem] = {}
        for event in sorted(events, key=lambda event: event.at, reverse=True):
            card = self.data.cards.get(event.title_id)
            kind = card.kind if card else ("show" if event.code else "movie")
            if kind not in kinds:
                continue
            if (item := items.get(event.title_id)) is not None:
                # An older import of a title already listed: count its episodes.
                items[event.title_id] = replace(item, more=item.more + event.episodes)
                continue
            items[event.title_id] = RecentItem(
                kind=kind,
                title_id=event.title_id,
                name=card.name if card and card.name else event.name,
                code=event.code,
                episode_name=event.episode_name,
                more=0,
                at=event.at,
                year=card.year if card else None,
                poster=card.poster if card else None,
                backdrop=card.backdrop if card else None,
            )
        result = list(items.values())
        return result[: self.count] if self.limit == LIMIT_COUNT else result


@dataclass(frozen=True, slots=True)
class DecisionData:
    """Titles waiting for a decision, and the server's count of them."""

    count: int
    items: list[DecisionItem]


class NeedsDecisionCoordinator(HolyArrsCoordinator[DecisionData | None]):
    """Titles on HolyArrs' Needs a decision screen (read only).

    The data is None while the server refuses the route: the API key lacks the
    manage_library permission, or the media part is switched off.
    """

    def __init__(
        self, hass: HomeAssistant, entry: HolyArrsConfigEntry, client: HolyArrsClient
    ) -> None:
        """Poll every few minutes."""
        super().__init__(hass, entry, client, "needs decision", DECISION_INTERVAL)
        self._refused = False

    async def _fetch(self) -> DecisionData | None:
        try:
            count, items = await self.client.get_needs_decision()
        except (HolyArrsForbiddenError, HolyArrsNotFoundError) as err:
            if not self._refused:
                LOGGER.warning(
                    "HolyArrs does not offer the needs decision list "
                    "(the API key needs manage_library, or the media part is off): %s",
                    err,
                )
            self._refused = True
            return None
        self._refused = False
        return DecisionData(count=count, items=items)
