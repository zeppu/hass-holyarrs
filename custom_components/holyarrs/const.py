"""Constants for the HolyArrs integration."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Final

DOMAIN: Final = "holyarrs"
LOGGER = logging.getLogger(__package__)

CONF_QUEUE_INTERVAL: Final = "queue_interval"
CONF_UPCOMING_LIMIT: Final = "upcoming_limit"
CONF_UPCOMING_DAYS: Final = "upcoming_days"
CONF_UPCOMING_COUNT: Final = "upcoming_count"
CONF_RECENT_LIMIT: Final = "recent_limit"
CONF_RECENT_DAYS: Final = "recent_days"
CONF_RECENT_COUNT: Final = "recent_count"

# How a list is cut: by a number of days, or by a number of items.
LIMIT_DAYS: Final = "days"
LIMIT_COUNT: Final = "count"

DEFAULT_QUEUE_INTERVAL: Final = 60  # seconds
DEFAULT_UPCOMING_DAYS: Final = 7
DEFAULT_RECENT_DAYS: Final = 7
DEFAULT_COUNT: Final = 10
UPCOMING_INTERVAL: Final = timedelta(minutes=15)
RECENT_INTERVAL: Final = timedelta(minutes=15)
UPDATE_INTERVAL: Final = timedelta(minutes=15)

DECISION_INTERVAL: Final = timedelta(minutes=5)

# In count mode the upcoming sensors look this far ahead for their items.
UPCOMING_COUNT_WINDOW_DAYS: Final = 60
# HolyArrs keeps 14 days of arrived titles on its Home screen.
RECENT_MAX_DAYS: Final = 14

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

# Home `arrived` card kinds belonging to each media type.
ARRIVED_KINDS: Final[dict[str, frozenset[str]]] = {
    MEDIA_SHOWS: frozenset({"show"}),
    MEDIA_MOVIES: frozenset({"movie"}),
    MEDIA_MUSIC: frozenset({"artist", "album"}),
}

# The upcoming movies sensor leaves cinema dates out: only dates you can get it.
UPCOMING_KINDS: Final[dict[str, frozenset[str]]] = {
    MEDIA_SHOWS: frozenset({"episode"}),
    MEDIA_MOVIES: frozenset({"digital", "physical"}),
    MEDIA_MUSIC: frozenset({"album"}),
}
