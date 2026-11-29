# HolyArrs for Home Assistant

A Home Assistant integration for [HolyArrs](https://docs.holyarrs.com), the
self-hosted manager for shows, movies and music. It shows your download queue,
what's coming up, and calendars of episodes, movie dates and album releases.

It uses the HolyArrs native API (`/api/v1`) and mostly reads: a key with the
**read** scope is enough. The one thing it writes is the update entity's
Install action, which needs more (see below).

## What you get

All entities sit on one device per HolyArrs server.

| Entity | What it shows |
| --- | --- |
| `sensor.holyarrs_queue` | Downloads that are waiting, downloading, stalled, paused, waiting to import, importing or need a decision. Each one is listed in the `downloads` attribute. |
| `sensor.holyarrs_upcoming_shows` | Episodes airing in the next *N* days (7 by default). |
| `sensor.holyarrs_upcoming_movies` | Digital and physical release dates in the next *N* days. Cinema dates are left out. |
| `sensor.holyarrs_upcoming_music` | Albums released in the next *N* days. |
| `sensor.holyarrs_recently_added_shows` | Shows with new episode files in the last *N* days (7 by default), newest first, one per show: its newest episode, and how many more came in (`more`). |
| `sensor.holyarrs_recently_added_movies` | Movies added in the last *N* days. |
| `sensor.holyarrs_recently_added_music` | Artists or albums added in the last *N* days. |
| `sensor.holyarrs_needs_decision` | Number of titles waiting for you to decide (every release tried, a conflict, and so on). Each one is listed in the `items` attribute with its title, kind, episode, year, reason and time. Read only; needs the `manage_library` permission, otherwise the sensor is not created. Updates every 5 minutes. |
| `calendar.holyarrs_shows` | Episodes, at their air time when HolyArrs knows it, otherwise all day. |
| `calendar.holyarrs_movies` | Cinema, digital and physical dates, all day. |
| `calendar.holyarrs_music` | Album releases, all day. |
| `update.holyarrs_server_update` | Whether a newer HolyArrs release is out: installed and latest version, and a link to the release notes. Its Install action asks HolyArrs to install the downloaded version once it is idle. |

The update entity reads HolyArrs' saved update state every 15 minutes. It never
asks the release feed itself, so it only knows about a release once HolyArrs'
own daily check has found it. Reading that state needs the `manage_library`
permission on the API key; without it the update entity is not created.
Install needs a key with the **admin** scope whose owner has the `users`
permission, and the updater must be switched on in HolyArrs.

Both the upcoming and the recently added sensors can instead show a fixed
number of items (see [Options](#options)).

Recently added comes from HolyArrs' import events (the newest 500), with names
and pictures from the arrived row of the Home screen. Reading events needs the
`manage_library` permission on the API key. Without it, the sensors fall back to
the arrived row alone (the last 14 days, without episode numbers).

When a part of HolyArrs is switched off (Music, for example), its sensors and
calendar are not created. Turn the part on and reload the integration to get
them.

The queue updates every 60 seconds, and the upcoming and recently added sensors
every 15 minutes.
The calendars ask HolyArrs for the dates you're looking at.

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

Movies list `title`, `year`, `release` (`digital` or `physical`) and `date`.
Music lists `artist`, `album`, `type` and `released`.

These list attributes are not saved to the recorder, so they don't fill up
your database.

## Install

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zeppu&repository=hass-holyarrs&category=integration)
[![Open your Home Assistant instance and start setting up HolyArrs.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=holyarrs)

The first button opens this repository in HACS on your Home Assistant. Download
it there and restart Home Assistant. Then use the second button to add the
integration.

### HACS (custom repository)

1. In HACS, open the menu ⋮ → **Custom repositories**.
2. Add `https://github.com/zeppu/hass-holyarrs` with the type **Integration**.
3. Find **HolyArrs** in HACS, download it, and restart Home Assistant.

### Manually

Copy `custom_components/holyarrs` into your Home Assistant `config/custom_components/`
folder and restart.

## Set up

1. In HolyArrs, open **My account → API keys** and make a key with the
   **read** scope. Copy it: it is only shown once. It starts with `hak_`.
2. In Home Assistant, go to **Settings → Devices & services → Add integration**
   and pick **HolyArrs**.
3. Enter the address you open HolyArrs at, with any URL base, for example
   `http://192.168.1.10:6262` or `https://example.com/holyarrs`, and the key.

The device's software version is read from HolyArrs' About page, which needs
the *settings* permission. If the key's owner doesn't have it, the version is
simply left blank.

The age-rating limit of the key's owner applies: a Kid's key only sees the
dates its limit allows.

### Options

**Settings → Devices & services → HolyArrs → Configure** opens a menu with three pages:

- **Queue**: seconds between queue updates (10–3600, default 60).
- **Upcoming**: limit the upcoming sensors by **days** ahead (1–60, default 7) or
  by **number of items** (1–100, default 10: the next items within 60 days).
- **Recently added**: limit the recently added sensors by **days** back (1–14,
  default 7) or by **number of titles** (1–100, default 10: the newest imports).

Each page's setting applies to all three media types.

## Upcoming Media Card

Each upcoming and recently added sensor also has a `data` attribute in the format of the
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

What each card shows by default:

- **Shows**: the show's name, the episode number (`S02E03`) and the episode name.
- **Movies**: the movie's title.
- **Music**: the artist and the album.

Recently added cards hold one title each:

- **Shows**: the show's name, the newest episode number and name, and `+N more`
  when more episodes of the show came in. A season pack shows as `S01E01-E24`.
- **Movies**: the movie's title.
- **Music**: the artist or album.

Recently added entries always carry the corner flag, since they are in your
library.

```yaml
type: custom:upcoming-media-card
entity: sensor.holyarrs_recently_added_shows
title: Recently added
image_style: fanart
```

You can change the lines with the card's own `title_text` and `line1_text` to
`line4_text` options. `$studio` holds the network and `$runtime` the runtime.

Pictures: HolyArrs serves many posters from its own `/api/v1/artwork/` address,
which needs the API key, so the integration leaves those out. Wide pictures
usually come from TMDB and load fine, so `image_style: fanart` shows the most
pictures.

The card's corner flag marks entries already in your library. HolyArrs doesn't
document which states mean that, so it is a best guess for now.

## Calendar card example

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
  read scope. Make a new one. If a key stops working later, Home Assistant asks
  you for a new one.
- **Diagnostics**: the integration's ⋮ menu → **Download diagnostics**. The
  key and address are removed from the file.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
ruff check .
pytest
```

`docs/openapi.json` is the HolyArrs API description the client was written
against (HolyArrs 5.15).

### Testing a pull request in Home Assistant

Every push to a pull request from this repository publishes a GitHub
pre-release of that commit, such as `v0.1.1-pr5.12`, and a comment on the pull
request names it. To install it, open HolyArrs in HACS, choose **Redownload**
from its menu and pick that version (turn on beta versions if it isn't listed).
Then restart Home Assistant.

The version is the next patch after the latest release, so it sorts above it.
Each new push replaces the pull request's previous pre-release, and closing the
pull request removes them all. Pull requests from forks get no pre-release,
because their workflow token cannot publish releases.

## License

MIT
