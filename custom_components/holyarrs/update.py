"""The HolyArrs server update entity."""

from __future__ import annotations

from homeassistant.components.update import UpdateEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import HolyArrsConfigEntry, UpdateCoordinator
from .entity import HolyArrsEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HolyArrsConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the update entity when the key may read the update state."""
    if entry.runtime_data.update is not None:
        async_add_entities([HolyArrsUpdate(entry.runtime_data.update, entry)])


class HolyArrsUpdate(HolyArrsEntity[UpdateCoordinator], UpdateEntity):
    """Whether a newer HolyArrs release is out (read only)."""

    def __init__(self, coordinator: UpdateCoordinator, entry: HolyArrsConfigEntry) -> None:
        """Set up the update entity."""
        super().__init__(coordinator, entry, "server")

    @property
    def installed_version(self) -> str | None:
        """The version the server runs."""
        return self.coordinator.data.installed

    @property
    def latest_version(self) -> str | None:
        """The newest release; the installed version when none is newer."""
        info = self.coordinator.data
        if info.newer and info.latest:
            return info.latest
        return info.installed

    @property
    def release_url(self) -> str | None:
        """The release page, when there is a newer release."""
        info = self.coordinator.data
        return info.link if info.newer else None
