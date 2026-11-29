"""Data for the Upcoming Media Card (custom-cards/upcoming-media-card).

The card reads a sensor's `data` attribute: a list whose first item holds the
card's default layout and whose other items are the entries to show.
"""

from __future__ import annotations

import re
from typing import Any

from .api import CalendarItem, RecentItem
from .const import MEDIA_MOVIES, MEDIA_MUSIC, MEDIA_SHOWS

EMPTY = "$empty"

# Only identifying details: the name, and for shows the episode number and name.
DEFAULTS: dict[str, dict[str, str]] = {
    MEDIA_SHOWS: {
        "title_default": "$title",
        "line1_default": "$number",
        "line2_default": "$episode",
        "line3_default": EMPTY,
        "line4_default": EMPTY,
        "icon": "mdi:television-classic",
    },
    MEDIA_MOVIES: {
        "title_default": "$title",
        "line1_default": EMPTY,
        "line2_default": EMPTY,
        "line3_default": EMPTY,
        "line4_default": EMPTY,
        "icon": "mdi:filmstrip",
    },
    MEDIA_MUSIC: {
        "title_default": "$title",
        "line1_default": "$episode",
        "line2_default": EMPTY,
        "line3_default": EMPTY,
        "line4_default": EMPTY,
        "icon": "mdi:album",
    },
}

# Slot states taken to mean the file is already in the Library (the card's
# corner flag). HolyArrs does not document its Slot states; this is a guess.
HAVE_STATES = frozenset({"owned", "have", "available", "imported", "done"})


def card_data(media: str, items: list[CalendarItem]) -> list[dict[str, Any]]:
    """The card's `data` list for one media type."""
    return [DEFAULTS[media], *(_card_item(item) for item in items)]


def _card_item(item: CalendarItem) -> dict[str, Any]:
    # The card takes an ISO time in UTC, or a bare day when no air time is known.
    airdate = item.date.strftime("%Y-%m-%dT%H:%M:%SZ") if item.timed else item.day.isoformat()

    if item.kind == "episode":
        number = _episode_code(item)
        episode = item.episode_name or ""
    elif item.kind == "album":
        number = ""
        episode = item.album or ""
    else:
        number = ""
        episode = ""

    return {
        "airdate": airdate,
        "title": item.name,
        "episode": episode,
        "number": number,
        "release": "",
        "runtime": item.runtime or "",
        "studio": item.network or "",
        "genres": "",
        "rating": "",
        "flag": item.state in HAVE_STATES,
        **_pictures(item.poster, item.backdrop),
    }


def _episode_code(item: CalendarItem) -> str:
    if item.season is None or item.episode is None:
        return ""
    return f"S{item.season:02d}E{item.episode:02d}"


def _pictures(poster: str | None, backdrop: str | None) -> dict[str, str]:
    """The card's `poster` and `fanart`.

    HolyArrs gives most posters as its own /api/v1/artwork links, which need the
    API key, so a browser cannot load them. The card's default poster view does
    not fall back to fanart, so the backdrop stands in for a missing poster, at
    TMDB's smaller backdrop size (the poster frame is narrow).
    """
    fanart = _public(backdrop)
    return {
        "poster": _public(poster) or _TMDB_W1280.sub("/w780/", fanart, count=1),
        "fanart": fanart,
    }


_TMDB_W1280 = re.compile(r"(?<=^https://image\.tmdb\.org/t/p)/w1280/")


def _public(url: str | None) -> str:
    """Keep only pictures a browser can load without the HolyArrs key."""
    if url and url.startswith(("https://", "http://")):
        return url
    return ""


# Recently added cards hold one title each. A show shows its newest episode, and
# a third line with how many more came in ("+3 more").
RECENT_DEFAULTS: dict[str, dict[str, str]] = {
    MEDIA_SHOWS: {**DEFAULTS[MEDIA_SHOWS], "line3_default": "$studio"},
    MEDIA_MOVIES: DEFAULTS[MEDIA_MOVIES],
    MEDIA_MUSIC: {**DEFAULTS[MEDIA_MUSIC], "line1_default": EMPTY},
}


def recent_card_data(media: str, items: list[RecentItem]) -> list[dict[str, Any]]:
    """The card's `data` list for recently added titles of one media type."""
    return [RECENT_DEFAULTS[media], *(_recent_item(item) for item in items)]


def _recent_item(item: RecentItem) -> dict[str, Any]:
    return {
        "airdate": item.at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "title": item.name,
        "episode": item.episode_name,
        "number": item.code,
        "release": "",
        "runtime": "",
        "studio": f"+{item.more} more" if item.more else "",
        "genres": "",
        "rating": "",
        "flag": True,
        **_pictures(item.poster, item.backdrop),
    }
