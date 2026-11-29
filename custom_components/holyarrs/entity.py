"""Base entity for HolyArrs."""

from __future__ import annotations

from homeassistant.const import CONF_URL
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HolyArrsConfigEntry, HolyArrsCoordinator


class HolyArrsEntity[C: HolyArrsCoordinator](CoordinatorEntity[C]):
    """An entity on the one device each HolyArrs server gets."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: C, entry: HolyArrsConfigEntry, key: str) -> None:
        """Name the entity and attach it to the server's device."""
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="HolyArrs",
            manufacturer="HolyArrs",
            sw_version=entry.runtime_data.version,
            configuration_url=entry.data[CONF_URL],
            entry_type=DeviceEntryType.SERVICE,
        )
