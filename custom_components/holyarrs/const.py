"""Constants for the HolyArrs integration."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Final

DOMAIN: Final = "holyarrs"
LOGGER = logging.getLogger(__package__)

CONF_QUEUE_INTERVAL: Final = "queue_interval"
CONF_UPCOMING_DAYS: Final = "upcoming_days"

DEFAULT_QUEUE_INTERVAL: Final = 60  # seconds
DEFAULT_UPCOMING_DAYS: Final = 7
UPCOMING_INTERVAL: Final = timedelta(minutes=15)

# /downloads/view returns at most this many of the newest downloads.
DOWNLOADS_LIMIT: Final = 500

# Download phases that count as "in the queue".
ACTIVE_PHASES: Final = frozenset(
    {
        "waiting",
        "downloading",
        "stalled",
        "paused",
        "waiting_to_import",
        "importing",
        "needs_a_decision",
    }
)

# Media types, matching the /calendar `titles` filter.
MEDIA_SHOWS: Final = "shows"
MEDIA_MOVIES: Final = "movies"
MEDIA_MUSIC: Final = "music"
MEDIA_TYPES: Final = (MEDIA_SHOWS, MEDIA_MOVIES, MEDIA_MUSIC)

# Calendar entry kinds belonging to each media type.
MEDIA_KINDS: Final[dict[str, frozenset[str]]] = {
    MEDIA_SHOWS: frozenset({"episode"}),
    MEDIA_MOVIES: frozenset({"cinema", "digital", "physical"}),
    MEDIA_MUSIC: frozenset({"album"}),
}

# The upcoming movies sensor leaves cinema dates out: only dates you can get it.
UPCOMING_KINDS: Final[dict[str, frozenset[str]]] = {
    MEDIA_SHOWS: frozenset({"episode"}),
    MEDIA_MOVIES: frozenset({"digital", "physical"}),
    MEDIA_MUSIC: frozenset({"album"}),
}
