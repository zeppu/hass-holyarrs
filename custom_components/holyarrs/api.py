"""Small async client for the HolyArrs native API (/api/v1).

Kept self-contained (no Home Assistant imports) so it can move into its own
library later.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, date, datetime
import re
from typing import Any

import aiohttp
from yarl import URL

API_PATH = "/api/v1"
DEFAULT_TIMEOUT = 15


class HolyArrsError(Exception):
    """Base error for the HolyArrs client."""


class HolyArrsConnectionError(HolyArrsError):
    """The server could not be reached or answered something unreadable."""


class HolyArrsAuthError(HolyArrsError):
    """The API key was refused (401)."""


class HolyArrsForbiddenError(HolyArrsAuthError):
    """The API key is valid but lacks the permission or scope (403)."""


class HolyArrsNotFoundError(HolyArrsError):
    """The route does not exist, or its part is switched off (404)."""


class HolyArrsResponseError(HolyArrsError):
    """Any other error answer."""

    def __init__(self, status: int, message: str) -> None:
        """Keep the HTTP status."""
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def normalize_url(url: str) -> str:
    """Return the server address without a trailing slash or /api/v1.

    Raises ValueError for anything that is not an http(s) address.
    """
    parsed = URL(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.host:
        raise ValueError(f"Not an http(s) address: {url}")
    path = parsed.path.rstrip("/")
    if path.endswith(API_PATH):
        path = path[: -len(API_PATH)]
    return str(parsed.with_path(path or "/").with_query(None).with_fragment(None)).rstrip("/")


@dataclass(frozen=True, slots=True)
class CalendarItem:
    """One entry of GET /calendar."""

    kind: str
    name: str
    date: datetime
    day: date
    timed: bool
    runtime: int | None
    title_id: int | None
    item_id: int | None
    season: int | None
    episode: int | None
    episode_name: str | None
    album: str | None
    album_type: str | None
    network: str | None
    year: int | None
    state: str | None
    poster: str | None = None
    backdrop: str | None = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> CalendarItem:
        """Build an item from its JSON."""
        when = _parse_datetime(data["date"])
        day = when.date()
        if data.get("air_day"):
            day = date.fromisoformat(data["air_day"])
        return cls(
            kind=data.get("kind", ""),
            name=data.get("name", ""),
            date=when,
            day=day,
            timed=bool(data.get("timed")),
            runtime=data.get("runtime") or None,
            title_id=data.get("title_id"),
            item_id=data.get("item_id"),
            season=data.get("season"),
            episode=data.get("episode"),
            episode_name=data.get("episode_name") or None,
            album=data.get("album") or None,
            album_type=data.get("album_type") or None,
            network=data.get("network") or None,
            year=data.get("year"),
            state=data.get("state") or None,
            poster=data.get("poster") or None,
            backdrop=data.get("backdrop") or None,
        )


@dataclass(frozen=True, slots=True)
class ArrivedItem:
    """One card of the Home screen's `arrived` row: a title with a new file.

    HolyArrs keeps the last 14 days here, one card per movie, show or artist.
    """

    kind: str
    title_id: int | None
    name: str
    year: int | None
    season: int | None
    at: datetime
    poster: str | None
    backdrop: str | None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> ArrivedItem:
        """Build an item from its JSON."""
        return cls(
            kind=data.get("kind", ""),
            title_id=data.get("title_id"),
            name=data.get("name", ""),
            year=data.get("year"),
            season=data.get("season"),
            at=_parse_datetime(data["at"]),
            poster=data.get("poster") or None,
            backdrop=data.get("backdrop") or None,
        )

    @classmethod
    def from_title(cls, data: dict[str, Any], at: datetime) -> ArrivedItem:
        """Build a card from a /titles/{id} body, for a title not in the arrived row."""
        artwork = data.get("artwork") or []
        return cls(
            kind=data.get("kind", ""),
            title_id=data["id"],
            name=data.get("name", ""),
            year=data.get("year"),
            season=None,
            at=at,
            poster=artwork[0] if artwork and isinstance(artwork[0], str) else None,
            backdrop=data.get("backdrop") or None,
        )


_EPISODE = re.compile(r"^(S\d+E\d+(?:-E\d+)?)(?:, (\d+) episodes)?\s*(.*)$")


@dataclass(frozen=True, slots=True)
class ImportEvent:
    """One `import_done` Event: a movie, album or some episodes placed in the Library."""

    title_id: int
    name: str
    code: str  # "S03E02", or "S01E01-E24" for a season pack; "" for a movie
    episode_name: str
    episodes: int  # episodes in this Event; 1 for a movie
    at: datetime

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> ImportEvent:
        """Build an event from its JSON.

        A show Event names its episodes in `episode`: "S01E02 The Mill" or
        "S01E01-E03, 3 episodes".
        """
        code, count, episode_name = "", 1, ""
        if match := _EPISODE.match(data.get("episode") or ""):
            code, found, episode_name = match.groups()
            count = int(found) if found else 1
        return cls(
            title_id=int(data["TitleID"]),
            name=data.get("title_name") or "",
            code=code,
            episode_name=episode_name,
            episodes=count,
            at=_parse_datetime(data["At"]),
        )


@dataclass(frozen=True, slots=True)
class RecentItem:
    """A title with new files: its newest import, and how many more came with it."""

    kind: str  # "movie", "show", "artist" or "album"
    title_id: int
    name: str
    code: str
    episode_name: str
    more: int  # further episodes of the title imported in the same window
    at: datetime
    year: int | None
    poster: str | None
    backdrop: str | None


@dataclass(frozen=True, slots=True)
class DecisionItem:
    """One title waiting for a person on HolyArrs' Needs a decision screen."""

    kind: str  # "movie", "show" or "artist"
    title: str
    year: int | None
    episode: str  # shows: "S01E02"; "" otherwise
    album: str  # artists: the album the download fills; "" otherwise
    why: str  # ran_out, conflict, not_replaced or not_sent
    reason: str  # the server's own words
    since: datetime

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> DecisionItem:
        """Build an item from its JSON."""
        episode = data.get("episode")
        label = ""
        if isinstance(episode, dict):
            label = episode.get("label") or ""
            if not label and episode.get("season") is not None:
                label = f"S{int(episode['season']):02d}E{int(episode.get('episode') or 0):02d}"
        return cls(
            kind=data.get("kind") or "",
            title=data["title"],
            year=data.get("year") or None,
            episode=label,
            album=data.get("album") or "",
            why=data.get("why") or "",
            reason=data.get("reason") or "",
            since=_parse_datetime(data["since"]),
        )


@dataclass(frozen=True, slots=True)
class UpdateInfo:
    """The saved state of HolyArrs's update check."""

    installed: str | None
    latest: str | None
    newer: bool
    link: str | None
    problem: str | None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> UpdateInfo:
        """Read a GET /app/update answer; keys the server leaves out are None."""
        return cls(
            installed=data.get("version") or None,
            latest=data.get("latest") or None,
            newer=bool(data.get("newer")),
            link=data.get("link") or None,
            problem=data.get("problem") or None,
        )


def _parse_datetime(value: str) -> datetime:
    """Parse an RFC 3339 date-time (or a bare date) as UTC-aware."""
    if len(value) == 10:
        return datetime.combine(date.fromisoformat(value), datetime.min.time(), UTC)
    # Python reads at most 6 fraction digits; HolyArrs sends up to 9.
    value = re.sub(r"(\.\d{6})\d+", r"\1", value.replace("Z", "+00:00"))
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


class HolyArrsClient:
    """Client for the parts of /api/v1 this integration uses (reads, plus update install)."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        url: str,
        api_key: str,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        """Store the session, server address and key."""
        self._session = session
        self._base = normalize_url(url) + API_PATH
        self._api_key = api_key
        self._timeout = timeout

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET a route and return its JSON body."""
        return await self._request("GET", path, params)

    async def _request(self, method: str, path: str, params: dict[str, Any] | None = None) -> Any:
        """Call a route and return its JSON body."""
        headers = {"X-Api-Key": self._api_key, "Accept": "application/json"}
        try:
            async with asyncio.timeout(self._timeout):
                async with self._session.request(
                    method, self._base + path, params=params, headers=headers
                ) as resp:
                    if resp.status >= 400:
                        message = await _error_message(resp)
                        if resp.status == 401:
                            raise HolyArrsAuthError(message)
                        if resp.status == 403:
                            raise HolyArrsForbiddenError(message)
                        if resp.status == 404:
                            raise HolyArrsNotFoundError(message)
                        raise HolyArrsResponseError(resp.status, message)
                    return await resp.json(content_type=None)
        except TimeoutError as err:
            raise HolyArrsConnectionError(f"Timed out reading {path}") from err
        except aiohttp.ClientError as err:
            raise HolyArrsConnectionError(f"Could not reach HolyArrs: {err}") from err
        except ValueError as err:
            raise HolyArrsConnectionError(f"Unreadable answer from {path}") from err

    async def get_me(self) -> dict[str, Any]:
        """Who the key belongs to (any read key may call this)."""
        return await self._get("/auth/me")

    async def get_about(self) -> dict[str, Any]:
        """Server version and system details (needs the settings permission)."""
        return await self._get("/app/about")

    async def get_update(self) -> UpdateInfo:
        """The update check's saved state (needs manage_library). Never asks the feed."""
        return UpdateInfo.from_json(await self._get("/app/update"))

    async def install_update(self) -> None:
        """Install the downloaded version once idle (needs the users permission)."""
        await self._request("POST", "/app/update/install")

    async def get_downloads(self, limit: int = 100) -> list[dict[str, Any]]:
        """The newest Downloads, as the Downloads screen shows them."""
        data = await self._get("/downloads/view", {"limit": limit})
        return list(data.get("downloads") or [])

    async def get_calendar(self, start: date, end: date, titles: str = "all") -> list[CalendarItem]:
        """Calendar dates between start and end (UTC days)."""
        data = await self._get(
            "/calendar",
            {"from": start.isoformat(), "to": end.isoformat(), "titles": titles},
        )
        items: list[CalendarItem] = []
        for entry in data.get("dates") or []:
            try:
                items.append(CalendarItem.from_json(entry))
            except (KeyError, TypeError, ValueError):
                continue  # skip an entry without a readable date
        return items

    async def get_import_events(self, limit: int = 500) -> list[ImportEvent]:
        """The newest `import_done` Events (needs the manage_library permission)."""
        data = await self._get("/events", {"kind": "import_done", "limit": limit})
        events: list[ImportEvent] = []
        for entry in data.get("events") or []:
            try:
                events.append(ImportEvent.from_json(entry))
            except (KeyError, TypeError, ValueError):
                continue  # skip an event without a title or readable time
        return sorted(events, key=lambda event: event.at, reverse=True)

    async def get_arrived(self) -> list[ArrivedItem]:
        """Titles with a new file in the last 14 days, newest first (Home's arrived row)."""
        data = await self._get("/home")
        items: list[ArrivedItem] = []
        for entry in data.get("arrived") or []:
            try:
                items.append(ArrivedItem.from_json(entry))
            except (KeyError, TypeError, ValueError):
                continue  # skip a card without a readable time
        return sorted(items, key=lambda item: item.at, reverse=True)

    async def get_needs_decision(self) -> tuple[int, list[DecisionItem]]:
        """Titles waiting for a decision, newest first, with the server's count.

        Needs the manage_library permission; 403 and 404 are raised for the caller.
        """
        data = await self._get("/needs-decision")
        items: list[DecisionItem] = []
        for entry in data.get("items") or []:
            try:
                items.append(DecisionItem.from_json(entry))
            except (KeyError, TypeError, ValueError, AttributeError):
                continue  # skip an entry without a title or readable time
        count = data.get("count")
        if not isinstance(count, int) or isinstance(count, bool):
            count = len(items)
        return count, sorted(items, key=lambda item: item.since, reverse=True)

    async def get_title(self, title_id: int) -> dict[str, Any]:
        """One title's details (GET /titles/{id})."""
        return await self._get(f"/titles/{title_id}")


async def _error_message(resp: aiohttp.ClientResponse) -> str:
    """Read the {"error": "..."} body, falling back to the status."""
    try:
        body = await resp.json(content_type=None)
    except (aiohttp.ClientError, ValueError):
        return f"HTTP {resp.status}"
    if isinstance(body, dict) and body.get("error"):
        return str(body["error"])
    return f"HTTP {resp.status}"
