# dc-backup-restore-verifier

**bverify** backs up a directory, then **proves the backup** by restoring it and verifying every byte — because a
backup you have never restored is a hope, not a recovery plan.

It is built around one idea: a restore drill, run automatically.

- **Back up.** Snapshot a directory into a content-addressed store. Identical files across snapshots are stored once
  (deduplication), and the store is an ordinary directory of blobs plus one JSON manifest per snapshot.
- **Prove it.** Restore any snapshot into a scratch area and re-hash every file that lands on disk, comparing it to
  the manifest. A corrupt blob, a missing blob, or a wrong-sized restore all fail the drill loudly.
- **Catch rot.** Scan the whole store and re-hash every blob to detect silent corruption before you need the data.
- **Report RPO/RTO.** Recovery Point Objective (how old the latest good snapshot is) and Recovery Time Objective
  (how long the measured restore took), each checked against a target, so the numbers go straight into a dashboard.

No agent, no server, no database — just Python and a directory you can inspect.

## Results

From `bverify measure` ([docs/results/measure.md](docs/results/measure.md),
[measure.json](docs/results/measure.json); reproduce with `tools/run_real.ps1`):

- **Restore fidelity.** A dataset is backed up, restored to scratch, re-hashed, and compared with the source:
  **6 of 6 files verified**, **100% fidelity**, **0 mismatches**.
- **Corruption detection.** A stored blob is corrupted on purpose — the integrity scan flags it **and** the restore
  drill fails, exactly as they should.
- **Deduplication.** Across two snapshots (13 file versions, one changed and one added), the store holds just
  **7 unique blobs** — the second backup added only 2 — a **46% saving**.
- **Regression trap.** **3/3** scenarios behave correctly: a clean backup verifies, a corrupted blob and a missing
  blob are both caught.

![measurement](docs/results/measure.png)

## Quick start

```bash
pip install .

# back up a directory, then prove the backup
bverify backup ./data --store ./backups
bverify verify --store ./backups           # restore the latest snapshot to scratch and check every byte

# scan the whole store for silent corruption
bverify check --store ./backups

# restore a snapshot for real
bverify restore <snapshot-id> --store ./backups --dest ./restored

# recovery objectives: snapshot age (RPO) and measured restore time (RTO)
bverify recovery --store ./backups --rpo-target 86400 --rto-target 60

# list snapshots, drop blobs no snapshot references
bverify snapshots --store ./backups
bverify prune --store ./backups
```

`verify`, `check` and `recovery` exit non-zero when something is wrong (a failed restore, a corrupt blob, a missed
objective), so they drop straight into a cron job or CI gate:

```bash
bverify verify --store ./backups -f json -o verify.json   # exit 1 on any problem
```

### With Docker

```bash
docker build -t bverify .
docker run --rm -v "$PWD/data:/data:ro" -v "$PWD/backups:/backups" bverify backup /data --store /backups
```

## How it works

Files are stored by the SHA-256 of their contents under `blobs/`, and each snapshot is a JSON manifest listing every
file with its hash, size, mode and mtime. A restore writes the blobs back out; a verify restores to scratch and
re-hashes what it wrote, so it exercises the real recovery path rather than trusting the manifest. See
[docs/method.md](docs/method.md) and [docs/architecture.md](docs/architecture.md), and
[docs/limitations.md](docs/limitations.md) for scope.

CI runs the same on Python 3.11–3.14, on Linux and Windows; runs a **disaster-recovery drill** in a container (seed
application data including a SQLite database, back it up, restore-verify it, then corrupt a blob and confirm the
checks catch it); and runs the Docker image end to end.

## License

MIT — see [LICENSE](LICENSE).
