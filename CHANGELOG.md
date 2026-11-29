# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.1] - 2026-11-29

### Fixed

- The README now says where to create an API key in HolyArrs: **Settings → Linked
  Apps → API**.

## [0.3.0] - 2026-11-29

### Removed

- The update entity's Install action. Starting an install (`POST /app/update/install`)
  fails on the HolyArrs server, so the integration no longer calls it. The entity
  stays as a read-only indicator of the installed and latest version, with the
  release link, and no longer needs admin scope or the `users` permission.

### Changed

- Rewrote the README: a header with the icon and badges, clearer install steps, a
  requirements section, a table of the API permission each feature needs, and
  corrected notes on card pictures. Removed `brands/README.md`, since the icon
  ships in the integration. Install steps now use the Home Assistant Marketplace (HACS
  became the Marketplace in 2026.11), with a short HACS note for older versions,
  and the Development section is gone.

## [0.2.0] - 2026-11-29

### Added

- Needs decision sensor (`sensor.holyarrs_needs_decision`): the number of titles
  waiting for a decision in HolyArrs (movies, shows and artists), with each one
  in the `items` attribute (title, kind, episode, year, why, reason, since).
  Read only. It needs the `manage_library` permission and is left out when the
  server refuses it or the part is switched off.
- An update entity (`update.holyarrs_server_update`) showing the installed and
  latest HolyArrs version and the release link, with an Install action. It reads
  the saved state every 15 minutes and never triggers a check. Reading needs the
  `manage_library` permission (without it the entity is not created); Install
  needs an admin-scope key with the `users` permission.
- A HolyArrs icon, shipped in the integration's `brand/` folder (Home Assistant
  2026.3 and later) so it shows in Home Assistant without the brands repository.
  The source SVG is in `assets/icon.svg`.
- Recently added shows, movies and music sensors, from HolyArrs' import events
  with names and pictures from the Home screen's arrived row. Shows look like
  upcoming ones (show, episode, episode name, added time), one entry per show
  with `more` for the other episodes. Without the `manage_library` permission they
  fall back to the arrived row. Includes Upcoming Media Card data.
- Options are now a menu with Queue, Upcoming and Recently added pages. The
  upcoming and recently added sensors can be limited by days or by number of items.

- Every push to a pull request publishes a pre-release that HACS can install, so
  changes can be tried in Home Assistant before merging. They are removed when
  the pull request closes.
- Upcoming Media Card support: each upcoming sensor has a `data` attribute in the
  card's format, showing the show name, episode number and episode name, the movie
  title, or the artist and album. Pictures that need the API key are left out.

### Fixed

- Upcoming Media Card entries showed no poster: HolyArrs gives posters only as
  key-protected `/api/v1/artwork` links, and the card's poster view has no
  fallback. The title's TMDB backdrop (at w780) now stands in for the poster.
- Recently added titles missing from the Home screen's arrived row had no
  pictures and a guessed kind (an album could show up as a movie). They are now
  looked up once with `/titles/{id}`.

## [0.1.0] - 2026-11-29

### Added

- First version of the HolyArrs integration, reading the native `/api/v1` API.
- UI setup with URL, API key and SSL verification; reauth when a key is refused.
- Options for the queue update interval and the days ahead for upcoming sensors.
- Queue sensor counting active downloads, with each download in its attributes.
- Upcoming shows, movies and music sensors (movies count digital and physical dates).
- Shows, movies and music calendars.
- Only the media types the server answers for get entities.
- Diagnostics with the API key and address redacted.
- README buttons to open the repository in HACS and to start setting up the integration.
- Tests, hassfest and HACS validation in GitHub Actions.

### Fixed

- Upcoming sensors and calendars were missing on some servers: the setup check asked
  for a calendar range starting and ending on the same day, and a refused (400) answer
  was taken to mean the media type was off. It now asks for a two-day range and logs a
  warning when a media type is refused.

[Unreleased]: https://github.com/zeppu/hass-holyarrs/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/zeppu/hass-holyarrs/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/zeppu/hass-holyarrs/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/zeppu/hass-holyarrs/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/zeppu/hass-holyarrs/releases/tag/v0.1.0
