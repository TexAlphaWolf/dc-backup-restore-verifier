# Limitations and scope

bverify is a focused backup-verification tool, not a full enterprise backup suite. What it deliberately does and
does not do:

- **File-level, crash-consistent snapshots.** bverify snapshots a directory tree as it finds it on disk. It does not
  quiesce applications or take application-consistent snapshots of a running database — if you back up a live
  database's files you should dump or snapshot it first (the lab backs up a SQLite dump, not the live file under
  writes). It restores regular files with their mode and mtime; it skips symlinks and special files.

- **Local store.** The repository is a plain directory of blobs and JSON manifests on local disk. Replicating it
  off-site, encrypting it at rest, and access control are left to your existing tooling (rsync, object storage,
  LUKS, …). The format is deliberately simple so those tools work on it directly.

- **SHA-256 content addressing, whole-file.** Deduplication is per whole file, not sub-file/block-level, so a small
  change to a large file stores the whole new version. This keeps the format trivial to reason about and verify, at
  the cost of less aggressive dedup than a chunking backup system.

- **Verification is the point, performance is not.** verify and check re-hash data to prove it, which is I/O bound by
  design. RTO is measured, not optimised; the tool is about *knowing* your restore works, not about being the fastest
  backup engine.

- **No scheduling or retention policy engine.** bverify takes a snapshot when you run it and prunes blobs no snapshot
  references; scheduling (cron) and which snapshots to keep are left to you. `recovery` gives the RPO/RTO numbers a
  scheduler or monitor can act on.
