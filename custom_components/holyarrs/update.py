"""The HolyArrs server update entity."""

from __future__ import annotations

from typing import Any

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import HolyArrsError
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
    """Whether a newer HolyArrs release is out, with an install action."""

    _attr_supported_features = UpdateEntityFeature.INSTALL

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

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        """Ask HolyArrs to install the downloaded version once it is idle."""
        try:
            await self.coordinator.client.install_update()
        except HolyArrsError as err:
            raise HomeAssistantError(f"Could not start the HolyArrs update: {err}") from err
        # The install is queued and the server restarts; poll again to see it.
        await self.coordinator.async_request_refresh()
