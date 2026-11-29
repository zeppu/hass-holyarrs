<p align="center">
  <img src="https://raw.githubusercontent.com/zeppu/hass-holyarrs/main/assets/icon-128.png" alt="HolyArrs" width="96" height="96">
</p>

<h1 align="center">HolyArrs for Home Assistant</h1>

<p align="center">
  See your <a href="https://docs.holyarrs.com">HolyArrs</a> downloads, new arrivals, upcoming episodes
  and server updates right in Home Assistant.
</p>

<p align="center">
  <a href="https://github.com/zeppu/hass-holyarrs/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/zeppu/hass-holyarrs?display_name=tag"></a>
  <a href="https://github.com/zeppu/hass-holyarrs/actions/workflows/tests.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/zeppu/hass-holyarrs/tests.yml?branch=main&label=tests"></a>
  <a href="https://github.com/hacs/integration"><img alt="HACS custom repository" src="https://img.shields.io/badge/HACS-custom-orange"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/github/license/zeppu/hass-holyarrs"></a>
</p>

HolyArrs is a self-hosted manager for shows, movies and music. This integration
reads its native API (`/api/v1`) and turns it into sensors, calendars and an
update entity, so you can build dashboards and automations around your library.

## Highlights

- **Download queue**: what's downloading, stalled or waiting to import.
- **Upcoming**: the next episodes, movie release dates and albums.
- **Recently added**: what was imported lately, shows with their newest episode.
- **Needs a decision**: a count and list of titles HolyArrs is waiting on you for.
- **Server updates**: an update entity that shows new HolyArrs releases and can install them.
- **Calendars** for shows, movies and music.
- **Upcoming Media Card** data on every upcoming and recently added sensor.

It mostly reads. The one thing it writes is the update entity's Install action,
which needs a more powerful key (see [Permissions](#permissions)).

## Requirements

- HolyArrs 5.15 or later, reachable from Home Assistant.
- Home Assistant 2025.1 or later, and [HACS](https://hacs.xyz) for the easy install.
- An API key from HolyArrs (see [Set up](#set-up)).

The integration's icon shows up on Home Assistant 2026.3 and later.

## Install

### With HACS (recommended)

HolyArrs isn't in the default HACS list yet, so add it as a custom repository.

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zeppu&repository=hass-holyarrs&category=integration)

1. Select the button above. It opens this repository in HACS on your Home
   Assistant and offers to add it. Or do it by hand: in HACS, open the menu ⋮ →
   **Custom repositories**, add `https://github.com/zeppu/hass-holyarrs` with the
   type **Integration**.
2. Find **HolyArrs** in HACS and select **Download**.
3. **Restart Home Assistant** (Settings → System → Restart).

### Manually

Copy the `custom_components/holyarrs` folder from this repository into your Home
Assistant `config/custom_components/` folder, then restart Home Assistant.

## Set up

1. In HolyArrs, open **My account → API keys** and create a key. The **read**
   scope is enough for most things; see [Permissions](#permissions) for the rest.
   Copy the key: it is only shown once, and starts with `hak_`.
2. In Home Assistant, go to **Settings → Devices & services → Add integration**
   and pick **HolyArrs**, or use this button:

   [![Open your Home Assistant instance and start setting up HolyArrs.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=holyarrs)

3. Enter the address you open HolyArrs at, including any URL base, for example
   `http://192.168.1.10:6262` or `https://example.com/holyarrs`, and the key.

All entities appear on one device per HolyArrs server. The age-rating limit of
the key's owner applies: a Kid's key only sees the dates its limit allows.

### Permissions

| You want | The key needs |
| --- | --- |
| Queue, upcoming sensors, calendars | **read** scope |
| Recently added with episode numbers | `manage_library` permission (without it, the last 14 days of the Home screen, without episodes) |
| Needs a decision sensor | `manage_library` (without it, no sensor) |
| Update entity | `manage_library` to read it; without it, no entity |
| Update entity: Install | **admin** scope, an owner with the `users` permission, and the updater switched on in HolyArrs |
| Server version on the device | `settings` permission (without it, the version is left blank) |

## What you get

| Entity | What it shows |
| --- | --- |
| `sensor.holyarrs_queue` | Downloads that are waiting, downloading, stalled, paused, waiting to import, importing or need a decision, listed in `downloads`. |
| `sensor.holyarrs_upcoming_shows` | Episodes airing in the next *N* days (7 by default). |
| `sensor.holyarrs_upcoming_movies` | Digital and physical release dates in the next *N* days. Cinema dates are left out. |
| `sensor.holyarrs_upcoming_music` | Albums released in the next *N* days. |
| `sensor.holyarrs_recently_added_shows` | Shows with new episode files in the last *N* days, newest first, one per show: its newest episode, and how many more came in (`more`). |
| `sensor.holyarrs_recently_added_movies` | Movies added in the last *N* days. |
| `sensor.holyarrs_recently_added_music` | Artists or albums added in the last *N* days. |
| `sensor.holyarrs_needs_decision` | Titles waiting for you to decide (every release tried, a conflict, and so on), listed in `items`. Read only. Updates every 5 minutes. |
| `calendar.holyarrs_shows` | Episodes, at their air time when HolyArrs knows it, otherwise all day. |
| `calendar.holyarrs_movies` | Cinema, digital and physical dates, all day. |
| `calendar.holyarrs_music` | Album releases, all day. |
| `update.holyarrs_server_update` | Installed and latest HolyArrs version, with a link to the release notes. **Install** asks HolyArrs to install the downloaded version once it is idle. |

When a part of HolyArrs is switched off (Music, for example), its sensors and
calendar are not created. Turn the part on and reload the integration to get them.

How often things update:

- The queue every 60 seconds (changeable in the options).
- Upcoming and recently added every 15 minutes.
- Needs a decision every 5 minutes.
- The update entity every 15 minutes. It only reads HolyArrs' saved state and
  never asks the release feed itself, so it knows about a release once HolyArrs'
  own daily check has found it.
- The calendars ask HolyArrs for the dates you're looking at.

### Example attributes

`sensor.holyarrs_queue`:

```yaml
downloads:
  - name: Orbit.Station.S02E01.1080p.WEB
    title: Orbit Station
    kind: show
    covers: S02E01
    phase: downloading
    progress: 42.5
    eta: 600
    size: 2147483648
    downloader: qBittorrent
```

`sensor.holyarrs_upcoming_shows`:

```yaml
days: 7
items:
  - show: Orbit Station
    episode: S02E03
    title: Docking
    airs: "2026-12-02T02:00:00+00:00"
    network: Northwind
```

`sensor.holyarrs_recently_added_shows`:

```yaml
items:
  - show: Orbit Station
    episode: S02E03
    title: Docking
    added: "2026-11-30T08:00:00.123456+00:00"
    more: 2
```

Upcoming movies list `title`, `year`, `release` (`digital` or `physical`) and
`date`. Upcoming music lists `artist`, `album`, `type` and `released`. These
list attributes are not saved to the recorder, so they don't fill up your database.

## Options

**Settings → Devices & services → HolyArrs → Configure** opens a menu with three pages:

- **Queue**: seconds between queue updates (10–3600, default 60).
- **Upcoming**: limit the upcoming sensors by **days** ahead (1–60, default 7) or
  by **number of items** (1–100, default 10: the next items within 60 days).
- **Recently added**: limit the recently added sensors by **days** back (1–14,
  default 7) or by **number of titles** (1–100, default 10: the newest imports).

Each page's setting applies to all three media types.

## Upcoming Media Card

Each upcoming and recently added sensor has a `data` attribute in the format of the
[Upcoming Media Card](https://github.com/custom-cards/upcoming-media-card), so
the card can show it directly, the way it shows
[Sonarr Upcoming Media](https://github.com/custom-components/sensor.sonarr_upcoming_media).
The sensors appear in the card's entity picker.

```yaml
type: custom:upcoming-media-card
entity: sensor.holyarrs_upcoming_shows
title: Upcoming shows
image_style: fanart
```

```yaml
type: custom:upcoming-media-card
entity: sensor.holyarrs_recently_added_shows
title: Recently added
image_style: fanart
```

What each card shows by default:

| | Upcoming | Recently added |
| --- | --- | --- |
| **Shows** | Name, episode number (`S02E03`), episode name | Name, newest episode number and name, and `+N more`. A season pack shows as `S01E01-E24` |
| **Movies** | Title | Title |
| **Music** | Artist and album | Artist or album |

Recently added entries always carry the card's corner flag, since they are in
your library. For upcoming entries the flag is a best guess, because HolyArrs
doesn't document which states mean "already downloaded".

You can change the lines with the card's own `title_text` and `line1_text` to
`line4_text` options. `$studio` holds the network (or `+N more`) and `$runtime`
the runtime.

**Pictures.** HolyArrs serves its posters from `/api/v1/artwork/`, which needs
the API key, so a browser can't load them and the integration leaves them out.
Backdrops come from TMDB and load fine. So `image_style: fanart` looks best, and
when a poster is missing the integration uses the backdrop in its place.

## More examples

A calendar card:

```yaml
type: calendar
initial_view: listWeek
entities:
  - calendar.holyarrs_shows
  - calendar.holyarrs_movies
  - calendar.holyarrs_music
```

An automation that tells you when the queue empties:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.holyarrs_queue
    below: 1
actions:
  - action: notify.notify
    data:
      message: HolyArrs has finished downloading.
```

## Troubleshooting

- **"HolyArrs refused the API key"**: the key was removed, or it lacks the
  scope it needs. Make a new one. If a key stops working later, Home Assistant
  asks you for a new one.
- **A sensor or the update entity is missing**: check [Permissions](#permissions),
  and that the part is switched on in HolyArrs. Reload the integration after
  changing either.
- **Posters are missing on a card**: use `image_style: fanart`, see
  [Pictures](#upcoming-media-card).
- **Diagnostics**: the integration's ⋮ menu → **Download diagnostics**. The
  key and address are removed from the file.

Found a bug? [Open an issue](https://github.com/zeppu/hass-holyarrs/issues) and
attach the diagnostics file.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
ruff check .
pytest
```

`docs/openapi.json` is the HolyArrs API description the client was written
against (HolyArrs 5.15). The icon's source is `assets/icon.svg`. Changes go in
through a pull request with an entry in `CHANGELOG.md`.

### Testing a pull request in Home Assistant

Every push to a pull request from this repository publishes a GitHub
pre-release of that commit, such as `v0.2.1-pr5.12`, and a comment on the pull
request names it. To install it, open HolyArrs in HACS, choose **Redownload**
from its menu and pick that version (turn on beta versions if it isn't listed).
Then restart Home Assistant.

The version is the next patch after the latest release, so it sorts above it.
Each new push replaces the pull request's previous pre-release, and closing the
pull request removes them all. Pull requests from forks get no pre-release,
because their workflow token cannot publish releases.

## License

MIT. The HolyArrs name and mark belong to the HolyArrs project.
