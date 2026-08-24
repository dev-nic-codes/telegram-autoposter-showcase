# Changelog

## 2026-08-24

- Synchronized the repository with the production runtime.
- Kept Telegram image previews as photos instead of file attachments.
- Sent previews to multiple administrators concurrently with bounded timeouts.
- Reused downloaded pending media during approval instead of downloading it twice.
- Moved approval uploads off the Telegram polling thread so menus remain responsive.
- Treated normal long-poll read timeouts as empty update batches rather than failures.
- Removed duplicate and unreachable admin-menu implementations.
- Expanded reliability tests and repaired the installation doctor for the current configuration API.

## 2026-08-12

- Published the complete application source and test suite.
- Added reproducible Windows and Linux setup paths.
- Added an installation diagnostic command and hardened systemd example.
- Corrected the standalone executable build paths for fresh clones.
- Pinned the dependency versions validated in production.
- Kept credentials, runtime state, traffic data, logs, media, and backups excluded.

## Included capabilities

- Multi-bot profile isolation
- Private Telegram approval panel
- Duplicate detection and weighted content scoring
- Gallery and video processing
- Health, analytics, backup, and recovery controls
