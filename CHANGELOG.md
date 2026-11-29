# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- README buttons to open the repository in HACS and to start setting up the integration.
- First version of the HolyArrs integration, reading the native `/api/v1` API.
- UI setup with URL, API key and SSL verification; reauth when a key is refused.
- Options for the queue update interval and the days ahead for upcoming sensors.
- Queue sensor counting active downloads, with each download in its attributes.
- Upcoming shows, movies and music sensors (movies count digital and physical dates).
- Shows, movies and music calendars.
- Only the media types the server answers for get entities.
- Diagnostics with the API key and address redacted.
- Tests, hassfest and HACS validation in GitHub Actions.
