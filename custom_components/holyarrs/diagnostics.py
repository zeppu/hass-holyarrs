"""Diagnostics for HolyArrs."""

from __future__ import annotations

from collections import Counter
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant

from .coordinator import HolyArrsConfigEntry

TO_REDACT = {CONF_API_KEY, CONF_URL}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HolyArrsConfigEntry
) -> dict[str, Any]:
    """Settings and a summary of what was last read, without the key or address."""
    data = entry.runtime_data
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "server": {
            "version": data.version,
            "media": sorted(data.media),
        },
        "queue": {
            "last_update_success": data.queue.last_update_success,
            "count": len(data.queue.data or []),
            "phases": dict(Counter(d.get("phase") for d in data.queue.data or [])),
        },
        "upcoming": {
            "last_update_success": data.upcoming.last_update_success,
            "days": data.upcoming.days,
            "kinds": dict(Counter(item.kind for item in data.upcoming.data or [])),
        },
        "recent": {
            "last_update_success": data.recent.last_update_success,
            "limit": data.recent.limit,
            "events": len(data.recent.data.events) if data.recent.data else 0,
        },
        "needs_decision": {
            "available": data.decisions is not None,
            "count": data.decisions.data.count if data.decisions and data.decisions.data else 0,
        },
        "update": {
            "enabled": data.update is not None,
            "last_update_success": data.update.last_update_success if data.update else None,
            "newer": data.update.data.newer if data.update and data.update.data else None,
        },
    }
