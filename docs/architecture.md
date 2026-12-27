# Architecture

bverify is a small, dependency-free Python package (matplotlib is an optional extra, only for the measurement figure).

```
source dir ──▶ store.backup ──▶ blobs/ (sha256-named)         manifest (snapshots/<id>.json)
                                   │                                   │
                        store.restore / verify.verify_snapshot ◀───────┘
                                   │
                   verify.integrity_check (re-hash every blob)
                   verify.rpo / rto
                                   ▼
                              report (text / json / markdown)
```

## Layers

- **`model`** — the dataclasses: `FileEntry`, `Snapshot` (a manifest), `VerifyResult`, `IntegrityResult`,
  `FileProblem`.
- **`hashing`** — streamed SHA-256 of a file or bytes, so a large file never has to fit in memory.
- **`store`** — the content-addressed repository. `backup()` walks a directory, stores each file's blob once
  (deduplicated) and writes a JSON manifest; `restore()` writes a snapshot back out; plus `snapshots()`, `latest()`,
  `all_blobs()`, `referenced_hashes()` and `prune()`.
- **`verify`** — the proofs: `verify_snapshot()` restores to scratch and re-hashes every file (the restore drill),
  `integrity_check()` re-hashes every stored blob and checks referenced blobs exist, and `rpo()` / `rto()` compute
  the recovery objectives.
- **`report`** — renders snapshots, a verify, an integrity scan and the RPO/RTO summary as text, JSON or markdown.
- **`measure`** — fidelity, corruption detection, dedup and the trap, plus the summary figure.
- **`cli`** — `backup`, `restore`, `verify`, `check`, `snapshots`, `prune`, `recovery`, `measure`.

## Why content-addressed storage

Storing files by the SHA-256 of their contents gives three things at once: **deduplication** (identical files, within
or across snapshots, are written once), **integrity** (a blob's name *is* its expected hash, so corruption is a hash
mismatch), and a **simple on-disk format** (a directory of blobs plus JSON manifests) that needs no database and can
be inspected, copied or synced with ordinary tools.

## Format on disk

```
store/
  blobs/<first 2 hex>/<full sha256>      # each unique file's content, once
  snapshots/<snapshot-id>.json           # { id, time, source, files: [ {path, sha256, size, mode, mtime} ] }
```
