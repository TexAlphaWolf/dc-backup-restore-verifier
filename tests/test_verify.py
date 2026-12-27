"""Verify (restore drill), integrity scan, and RPO/RTO."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from bverify import verify
from bverify.store import Store


def test_verify_ok(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    v = verify.verify_snapshot(store, "s1", tmp_path / "scratch")
    assert v.ok and v.verified == v.files == 4
    assert v.fidelity == 1.0
    assert v.restore_seconds >= 0


def test_verify_catches_corrupt_blob(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    snap = store.backup(source, snapshot_id="s1")
    verify.corrupt_blob(store, sorted(snap.unique_hashes)[0])
    v = verify.verify_snapshot(store, "s1", tmp_path / "scratch")
    assert not v.ok
    assert any(p.kind == "corrupt-blob" for p in v.problems)


def test_verify_catches_missing_blob(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    snap = store.backup(source, snapshot_id="s1")
    store.blob_path(snap.files[0].sha256).unlink()
    v = verify.verify_snapshot(store, "s1", tmp_path / "scratch")
    assert not v.ok
    assert any(p.kind == "missing-blob" for p in v.problems)


def test_integrity_ok(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    r = verify.integrity_check(store)
    assert r.ok and r.ok_blobs == r.blobs == 3


def test_integrity_catches_corruption(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    snap = store.backup(source, snapshot_id="s1")
    verify.corrupt_blob(store, sorted(snap.unique_hashes)[0])
    r = verify.integrity_check(store)
    assert not r.ok and any(p.kind == "corrupt-blob" for p in r.problems)


def test_integrity_catches_missing_referenced_blob(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    snap = store.backup(source, snapshot_id="s1")
    store.blob_path(snap.files[0].sha256).unlink()
    r = verify.integrity_check(store)
    assert any(p.kind == "missing-blob" for p in r.problems)


def test_rpo(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    now = datetime.now(UTC) + timedelta(seconds=100)
    info = verify.rpo(store, target_seconds=200, now=now)
    assert 99 <= info["age_seconds"] <= 101 and info["met"]
    assert not verify.rpo(store, target_seconds=10, now=now)["met"]


def test_rpo_no_snapshots(tmp_path: Path) -> None:
    info = verify.rpo(Store(tmp_path / "store"))
    assert info["latest"] is None and info["met"] is False


def test_rto(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    v = verify.verify_snapshot(store, "s1", tmp_path / "scratch")
    assert verify.rto(v, target_seconds=3600)["met"]
    assert not verify.rto(v, target_seconds=-1)["met"]


def test_restore_matches_source_detects_differences(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    dest = tmp_path / "restored"
    store.restore("s1", dest)
    assert verify.restore_matches_source(dest, source) == []
    # tamper with the restored tree: change one file, add one, drop one
    (dest / "a.txt").write_bytes(b"different")
    (dest / "extra.txt").write_bytes(b"x")
    (dest / "c.cfg").unlink()
    probs = {p.kind for p in verify.restore_matches_source(dest, source)}
    assert probs == {"hash-mismatch", "extra-file", "missing-file"}
