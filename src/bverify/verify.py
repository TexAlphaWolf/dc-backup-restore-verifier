"""Proving a backup: restore a snapshot and check every byte, scan the store for corruption, and report RPO/RTO."""

from __future__ import annotations

import os
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bverify.hashing import hash_file
from bverify.model import FileProblem, IntegrityResult, VerifyResult
from bverify.store import Store

_BUF = 1024 * 1024


def verify_snapshot(store: Store, snapshot_id: str, scratch: str | Path) -> VerifyResult:
    """Restore a snapshot into a scratch directory and confirm each file hashes and sizes exactly as recorded.

    This is a real restore drill: it writes the files out from the stored blobs and re-hashes what landed on disk,
    so it catches a corrupt blob, a missing blob, or a restore that produced the wrong bytes.
    """
    snap = store.load_snapshot(snapshot_id)
    out = Path(scratch)
    out.mkdir(parents=True, exist_ok=True)
    result = VerifyResult(snapshot_id=snapshot_id, files=len(snap.files))

    start = time.perf_counter()
    for entry in snap.files:
        blob = store.blob_path(entry.sha256)
        if not blob.exists():
            result.problems.append(FileProblem(entry.path, "missing-blob", entry.sha256))
            continue
        target = out / entry.path
        target.parent.mkdir(parents=True, exist_ok=True)
        with blob.open("rb") as fi, target.open("wb") as fo:
            while chunk := fi.read(_BUF):
                fo.write(chunk)
        actual = hash_file(target)
        if actual != entry.sha256:
            result.problems.append(
                FileProblem(entry.path, "corrupt-blob", f"expected {entry.sha256[:12]}, got {actual[:12]}")
            )
            continue
        if target.stat().st_size != entry.size:
            result.problems.append(FileProblem(entry.path, "size-mismatch", f"expected {entry.size}"))
            continue
        os.utime(target, (entry.mtime, entry.mtime))
        result.verified += 1
    result.restore_seconds = time.perf_counter() - start
    return result


def integrity_check(store: Store) -> IntegrityResult:
    """Re-hash every stored blob to detect silent corruption, and confirm every referenced blob is present."""
    result = IntegrityResult()
    present = set(store.all_blobs())
    for sha in sorted(present):
        result.blobs += 1
        if hash_file(store.blob_path(sha)) == sha:
            result.ok_blobs += 1
        else:
            result.problems.append(FileProblem(sha, "corrupt-blob", "blob content does not match its hash"))
    for ref in sorted(store.referenced_hashes()):
        if ref not in present:
            result.problems.append(
                FileProblem(ref, "missing-blob", "referenced by a snapshot but absent from the store")
            )
    return result


def rpo(store: Store, target_seconds: float | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Recovery Point Objective: how old the most recent snapshot is, and whether it meets the target."""
    latest = store.latest()
    if latest is None:
        return {"latest": None, "age_seconds": None, "target_seconds": target_seconds, "met": False}
    moment = now or datetime.now(UTC)
    age = (moment - datetime.fromisoformat(latest.time)).total_seconds()
    met = target_seconds is None or age <= target_seconds
    return {
        "latest": latest.id,
        "latest_time": latest.time,
        "age_seconds": age,
        "target_seconds": target_seconds,
        "met": met,
    }


def rto(verify: VerifyResult, target_seconds: float | None = None) -> dict[str, Any]:
    """Recovery Time Objective: how long the restore drill took, and whether it meets the target."""
    met = target_seconds is None or verify.restore_seconds <= target_seconds
    return {
        "restore_seconds": round(verify.restore_seconds, 4),
        "target_seconds": target_seconds,
        "met": met,
        "verified": verify.ok,
    }


def corrupt_blob(store: Store, sha: str) -> None:
    """Test helper: overwrite a stored blob with different bytes so integrity/verify can be shown catching it."""
    blob = store.blob_path(sha)
    blob.write_bytes(b"corrupted-" + os.urandom(16))


def restore_matches_source(restored: str | Path, source: str | Path) -> list[FileProblem]:
    """Compare a restored tree against the original source tree, file by file (used in the measurement)."""
    problems: list[FileProblem] = []
    src, dst = Path(source), Path(restored)
    src_files = {p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file()}
    dst_files = {p.relative_to(dst).as_posix() for p in dst.rglob("*") if p.is_file()}
    for missing in sorted(src_files - dst_files):
        problems.append(FileProblem(missing, "missing-file", "in source but not restored"))
    for extra in sorted(dst_files - src_files):
        problems.append(FileProblem(extra, "extra-file", "restored but not in source"))
    for common in sorted(src_files & dst_files):
        if hash_file(src / common) != hash_file(dst / common):
            problems.append(FileProblem(common, "hash-mismatch", "restored content differs from source"))
    return problems


def wipe(path: str | Path) -> None:
    p = Path(path)
    if p.exists():
        shutil.rmtree(p)
