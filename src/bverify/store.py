"""The backup repository: a content-addressed blob store plus one JSON manifest per snapshot.

Files are stored by the SHA-256 of their contents, so identical files across snapshots are stored once (dedup).
A snapshot manifest lists every file with its hash, size, mode and mtime, which is all a restore needs.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from bverify.hashing import hash_file
from bverify.model import FileEntry, Snapshot

_BUF = 1024 * 1024


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.blobs = self.path / "blobs"
        self.snaps = self.path / "snapshots"
        self.blobs.mkdir(parents=True, exist_ok=True)
        self.snaps.mkdir(parents=True, exist_ok=True)

    # --- blobs ---------------------------------------------------------------
    def blob_path(self, sha: str) -> Path:
        return self.blobs / sha[:2] / sha

    def has_blob(self, sha: str) -> bool:
        return self.blob_path(sha).exists()

    def write_blob(self, src: Path, sha: str) -> bool:
        """Copy a file into the store under its hash. True if newly written, False if already present (deduped)."""
        dest = self.blob_path(sha)
        if dest.exists():
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        with src.open("rb") as fi, tmp.open("wb") as fo:
            while chunk := fi.read(_BUF):
                fo.write(chunk)
        tmp.replace(dest)
        return True

    def all_blobs(self) -> list[str]:
        return sorted(p.name for p in self.blobs.rglob("*") if p.is_file() and not p.name.endswith(".tmp"))

    # --- snapshots -----------------------------------------------------------
    def _new_id(self) -> str:
        base = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        snap_id = base
        n = 0
        while (self.snaps / f"{snap_id}.json").exists():
            n += 1
            snap_id = f"{base}-{n}"
        return snap_id

    def backup(self, source: str | Path, snapshot_id: str | None = None) -> Snapshot:
        """Snapshot a directory: store each file's blob (deduplicated) and write the manifest."""
        root = Path(source)
        if not root.is_dir():
            raise NotADirectoryError(f"source is not a directory: {source}")
        snap = Snapshot(id=snapshot_id or self._new_id(), time=_now(), source=str(root))
        for f in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
            sha = hash_file(f)
            self.write_blob(f, sha)
            st = f.stat()
            rel = f.relative_to(root).as_posix()
            snap.files.append(
                FileEntry(path=rel, sha256=sha, size=st.st_size, mode=st.st_mode & 0o777, mtime=st.st_mtime)
            )
        (self.snaps / f"{snap.id}.json").write_text(json.dumps(snap.to_dict(), indent=2), encoding="utf-8")
        return snap

    def load_snapshot(self, snapshot_id: str) -> Snapshot:
        p = self.snaps / f"{snapshot_id}.json"
        if not p.exists():
            raise FileNotFoundError(f"no such snapshot: {snapshot_id}")
        return Snapshot.from_dict(json.loads(p.read_text(encoding="utf-8")))

    def snapshots(self) -> list[Snapshot]:
        snaps = [Snapshot.from_dict(json.loads(p.read_text(encoding="utf-8"))) for p in self.snaps.glob("*.json")]
        return sorted(snaps, key=lambda s: s.time)

    def latest(self) -> Snapshot | None:
        snaps = self.snapshots()
        return snaps[-1] if snaps else None

    def restore(self, snapshot_id: str, dest: str | Path) -> Snapshot:
        """Write every file of a snapshot into dest, from the stored blobs, restoring mode and mtime."""
        snap = self.load_snapshot(snapshot_id)
        out = Path(dest)
        out.mkdir(parents=True, exist_ok=True)
        for entry in snap.files:
            blob = self.blob_path(entry.sha256)
            if not blob.exists():
                raise FileNotFoundError(f"missing blob for {entry.path}: {entry.sha256}")
            target = out / entry.path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(blob, target)
            os.chmod(target, entry.mode)
            os.utime(target, (entry.mtime, entry.mtime))
        return snap

    def referenced_hashes(self) -> set[str]:
        refs: set[str] = set()
        for snap in self.snapshots():
            refs |= snap.unique_hashes
        return refs

    def prune(self) -> list[str]:
        """Delete blobs no snapshot references any more. Returns the hashes removed."""
        refs = self.referenced_hashes()
        removed = []
        for sha in self.all_blobs():
            if sha not in refs:
                self.blob_path(sha).unlink()
                removed.append(sha)
        return removed


def _now() -> str:
    return datetime.now(UTC).isoformat()
