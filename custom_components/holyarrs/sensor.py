"""Queue, upcoming and recently added sensors for HolyArrs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import CalendarItem, DecisionItem, RecentItem
from .const import (
    ARRIVED_KINDS,
    MEDIA_MOVIES,
    MEDIA_MUSIC,
    MEDIA_SHOWS,
    MEDIA_TYPES,
    UPCOMING_KINDS,
)
from .coordinator import (
    HolyArrsConfigEntry,
    NeedsDecisionCoordinator,
    QueueCoordinator,
    RecentCoordinator,
    UpcomingCoordinator,
)
from .entity import HolyArrsEntity
from .upcoming_media import card_data, recent_card_data

UNITS = {MEDIA_SHOWS: "episodes", MEDIA_MOVIES: "movies", MEDIA_MUSIC: "albums"}
RECENT_UNITS = {MEDIA_SHOWS: "shows", MEDIA_MOVIES: "movies", MEDIA_MUSIC: "artists"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HolyArrsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the queue sensor, and upcoming and recently added sensors per media type."""
    data = entry.runtime_data
    entities: list[SensorEntity] = [HolyArrsQueueSensor(data.queue, entry)]
    for media in MEDIA_TYPES:
        if media in data.media:
            entities.append(HolyArrsUpcomingSensor(data.upcoming, entry, media))
            entities.append(HolyArrsRecentSensor(data.recent, entry, media))
    if data.decisions is not None:
        entities.append(HolyArrsNeedsDecisionSensor(data.decisions, entry))
    async_add_entities(entities)


WHY_TEXT = {
    "ran_out": "ran out of releases",
    "conflict": "conflict",
    "not_replaced": "not replaced",
    "not_sent": "not sent",
}


class HolyArrsNeedsDecisionSensor(HolyArrsEntity[NeedsDecisionCoordinator], SensorEntity):
    """Titles waiting for a person to decide (read only)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "titles"
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, coordinator: NeedsDecisionCoordinator, entry: HolyArrsConfigEntry) -> None:
        """Set up the needs decision sensor."""
        super().__init__(coordinator, entry, "needs_decision")

    @property
    def native_value(self) -> int | None:
        """Number of items needing a decision (None if the server stops offering it)."""
        data = self.coordinator.data
        return data.count if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Each item with the reason in plain words."""
        data = self.coordinator.data
        return {"items": [_describe_decision(item) for item in data.items] if data else []}


def _describe_decision(item: DecisionItem) -> dict[str, Any]:
    """A short, readable form of one item that needs a decision."""
    described: dict[str, Any] = {"title": item.title, "kind": item.kind}
    if item.kind == "show":
        described["episode"] = item.episode
    if item.kind == "artist":
        described["album"] = item.album
    described.update(
        {
            "year": item.year,
            "why": WHY_TEXT.get(item.why, item.why),
            "reason": item.reason,
            "since": item.since.isoformat(),
        }
    )
    return described


class HolyArrsQueueSensor(HolyArrsEntity[QueueCoordinator], SensorEntity):
    """Downloads waiting, downloading or importing."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "downloads"
    _unrecorded_attributes = frozenset({"downloads"})

    def __init__(self, coordinator: QueueCoordinator, entry: HolyArrsConfigEntry) -> None:
        """Set up the queue sensor."""
        super().__init__(coordinator, entry, "queue")

    @property
    def native_value(self) -> int:
        """Number of downloads in the queue."""
        return len(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Each download with its progress."""
        return {
            "downloads": [
                {
                    "name": d.get("name"),
                    "title": d.get("title"),
                    "kind": d.get("kind"),
                    "covers": d.get("covers") or d.get("album"),
                    "phase": d.get("phase"),
                    "progress": d.get("progress"),
                    "eta": d.get("eta"),
                    "size": d.get("size"),
                    "downloader": d.get("downloader"),
                }
                for d in self.coordinator.data
            ]
        }


class HolyArrsUpcomingSensor(HolyArrsEntity[UpcomingCoordinator], SensorEntity):
    """Episodes, movies or albums coming in the next days."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"items", "data"})

    def __init__(
        self, coordinator: UpcomingCoordinator, entry: HolyArrsConfigEntry, media: str
    ) -> None:
        """Set up the sensor for one media type."""
        super().__init__(coordinator, entry, f"upcoming_{media}")
        self._media = media
        self._kinds = UPCOMING_KINDS[media]
        self._attr_native_unit_of_measurement = UNITS[media]

    def _items(self) -> list[CalendarItem]:
        return self.coordinator.limited(self._kinds)

    @property
    def native_value(self) -> int:
        """Number of upcoming entries."""
        return len(self._items())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Each upcoming entry, the window it covers, and Upcoming Media Card data."""
        items = self._items()
        return {
            "days": self.coordinator.days,
            "items": [_describe(item) for item in items],
            "data": card_data(self._media, items),
        }


class HolyArrsRecentSensor(HolyArrsEntity[RecentCoordinator], SensorEntity):
    """Shows, movies or artists with a new file, newest first."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"items", "data"})

    def __init__(
        self, coordinator: RecentCoordinator, entry: HolyArrsConfigEntry, media: str
    ) -> None:
        """Set up the sensor for one media type."""
        super().__init__(coordinator, entry, f"recent_{media}")
        self._media = media
        self._kinds = ARRIVED_KINDS[media]
        self._attr_native_unit_of_measurement = RECENT_UNITS[media]

    @property
    def native_value(self) -> int:
        """Number of recently added titles."""
        return len(self.coordinator.limited(self._kinds))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Each recently added title, and Upcoming Media Card data."""
        items = self.coordinator.limited(self._kinds)
        return {
            "items": [_describe_recent(item) for item in items],
            "data": recent_card_data(self._media, items),
        }


def _describe_recent(item: RecentItem) -> dict[str, Any]:
    """A short, readable form of one recently added title, like `_describe`."""
    if item.kind == "show":
        return {
            "show": item.name,
            "episode": item.code,
            "title": item.episode_name,
            "added": item.at.isoformat(),
            "more": item.more,
        }
    return {"title": item.name, "year": item.year, "added": item.at.isoformat()}


def _describe(item: CalendarItem) -> dict[str, Any]:
    """A short, readable form of one calendar entry."""
    when = item.date.isoformat() if item.timed else item.day.isoformat()
    if item.kind == "episode":
        return {
            "show": item.name,
            "episode": episode_code(item),
            "title": item.episode_name,
            "airs": when,
            "network": item.network,
        }
    if item.kind == "album":
        return {
            "artist": item.name,
            "album": item.album,
            "type": item.album_type,
            "released": when,
        }
    return {"title": item.name, "year": item.year, "release": item.kind, "date": when}


def episode_code(item: CalendarItem) -> str:
    """SxxEyy, or what is known of it."""
    if item.season is None or item.episode is None:
        return ""
    return f"S{item.season:02d}E{item.episode:02d}"
