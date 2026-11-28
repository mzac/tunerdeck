# Changelog

All notable changes are documented here. This project follows [Semantic Versioning](https://semver.org/).

## [0.1.0] — 2026-11-28

First release. Extracted from the HDHomeRun plugin of [UHLD](https://github.com/mzac/uhld) and rebuilt as a standalone app.

### Added
- Automatic retry when the HDHomeRun briefly refuses a stream, and plain-language errors from its `X-HDHomeRun-Error` codes (tuners in use, weak signal, DRM).
- Live TV in every major browser (Chrome, Edge, Firefox, Opera, Safari; iPhone, iPad and Android) via HLS: hls.js, or native playback on iOS.
- Up to 4 simultaneous streams in a responsive grid; tap a tile to choose its audio.
- Pause/resume live TV with a 60-second server buffer, LIVE indicator and "Go live" button; Stop per tile and Stop all.
- Program guide (SiliconDust cloud) with now/next, a scrollable grid and show details.
- Channel list with search (by channel or show), favorites, now-playing progress.
- Accounts with admin/viewer roles, first-run default login shown on the login page until changed, forced password change, login throttling.
- Admin settings: device host/port, "Find my HDHomeRun", stream limit, default quality, channel scan, tuner signal, active streams (with stop), user management.
- Per-device quality (360p / 540p / 720p).
- Global stream limit capped by tuner count; idle streams stopped automatically; tab close releases tuners via `sendBeacon`.
- Docker image (amd64/arm64, non-root), Compose files, Kubernetes manifests, reverse-proxy examples.
- Fake HDHomeRun for demos, development, CI and screenshots.
- pytest suite and a Playwright end-to-end run in CI.
