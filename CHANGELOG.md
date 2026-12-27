# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses semantic versioning.

## [1.0.0] - 2026-12-27

### Added

- First stable release.
- `bverify` CLI: `backup`, `restore`, `verify`, `check`, `snapshots`, `prune`, `recovery`, `measure`.
- Content-addressed, deduplicating backup store (blobs + per-snapshot JSON manifests).
- Restore drill: restore a snapshot to scratch and re-hash every file to prove the backup.
- Integrity scan that re-hashes every stored blob to detect silent corruption, and checks referenced blobs exist.
- RPO (snapshot age) and RTO (measured restore time) reporting against targets.
- Measurement: restore fidelity, corruption detection, deduplication and a regression trap, with a summary figure.
- Docker image, a containerised disaster-recovery drill, and CI across Python 3.11-3.14 on Linux and Windows.
