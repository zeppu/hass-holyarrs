"""Shows, Movies and Music calendars for HolyArrs."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import CalendarItem, HolyArrsError
from .const import MEDIA_KINDS, MEDIA_TYPES
from .coordinator import HolyArrsConfigEntry, UpcomingCoordinator
from .entity import HolyArrsEntity
from .sensor import episode_code

DEFAULT_RUNTIME = 30  # minutes, for a timed episode without a runtime
RELEASE_NAMES = {"cinema": "Cinema", "digital": "Digital", "physical": "Physical"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HolyArrsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add one calendar per media type the server has."""
    data = entry.runtime_data
    async_add_entities(
        HolyArrsCalendar(data.upcoming, entry, media)
        for media in MEDIA_TYPES
        if media in data.media
    )


class HolyArrsCalendar(HolyArrsEntity[UpcomingCoordinator], CalendarEntity):
    """Calendar of one media type."""

    def __init__(
        self, coordinator: UpcomingCoordinator, entry: HolyArrsConfigEntry, media: str
    ) -> None:
        """Set up the calendar."""
        super().__init__(coordinator, entry, media)
        self._media = media
        self._kinds = MEDIA_KINDS[media]

    @property
    def event(self) -> CalendarEvent | None:
        """The event happening now, or the next one."""
        now = dt_util.now()
        for event in self._to_events(self.coordinator.data):
            if _end_datetime(event) > now:
                return event
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Events between two times, asked from the server as UTC days."""
        start_day = dt_util.as_utc(start_date).date() - timedelta(days=1)
        end_day = dt_util.as_utc(end_date).date() + timedelta(days=1)
        try:
            items = await self.coordinator.client.get_calendar(start_day, end_day, self._media)
        except HolyArrsError as err:
            raise HomeAssistantError(f"Could not read the HolyArrs calendar: {err}") from err
        return [
            event
            for event in self._to_events(items)
            if _start_datetime(event) < end_date and _end_datetime(event) > start_date
        ]

    def _to_events(self, items: list[CalendarItem]) -> list[CalendarEvent]:
        events = [to_event(item) for item in items if item.kind in self._kinds]
        return sorted(events, key=_start_datetime)


def to_event(item: CalendarItem) -> CalendarEvent:
    """Turn a calendar entry into a Home Assistant event."""
    if item.kind == "episode":
        parts = [item.name, episode_code(item), item.episode_name or ""]
        summary = " – ".join(p for p in parts if p)
        description = item.network
        if item.timed:
            start: date | datetime = dt_util.as_local(item.date)
            end: date | datetime = start + timedelta(minutes=item.runtime or DEFAULT_RUNTIME)
        else:
            start, end = item.day, item.day + timedelta(days=1)
    elif item.kind == "album":
        summary = f"{item.name} – {item.album}" if item.album else item.name
        description = item.album_type
        start, end = item.day, item.day + timedelta(days=1)
    else:
        summary = f"{item.name} ({RELEASE_NAMES.get(item.kind, item.kind)})"
        description = str(item.year) if item.year else None
        start, end = item.day, item.day + timedelta(days=1)

    uid = f"{item.kind}-{item.title_id}-{item.item_id or ''}-{item.day.isoformat()}"
    return CalendarEvent(start=start, end=end, summary=summary, description=description, uid=uid)


def _start_datetime(event: CalendarEvent) -> datetime:
    return _as_datetime(event.start)


def _end_datetime(event: CalendarEvent) -> datetime:
    return _as_datetime(event.end)


def _as_datetime(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    return dt_util.start_of_local_day(value)
