"""The content-addressed store: backup, restore, dedup, snapshots, prune."""

from __future__ import annotations

from pathlib import Path

import pytest

from bverify.hashing import hash_bytes, hash_file
from bverify.store import Store


def test_backup_restore_roundtrip(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    snap = store.backup(source, snapshot_id="s1")
    assert len(snap.files) == 4
    dest = tmp_path / "restored"
    store.restore("s1", dest)
    for entry in snap.files:
        assert (dest / entry.path).read_bytes() == (source / entry.path).read_bytes()


def test_dedup_within_snapshot(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    # 4 files but two share content -> 3 unique blobs
    assert len(store.all_blobs()) == 3


def test_dedup_across_snapshots(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    blobs1 = len(store.all_blobs())
    (source / "a.txt").write_bytes(b"changed\n")  # one file changes
    store.backup(source, snapshot_id="s2")
    assert len(store.all_blobs()) == blobs1 + 1  # only the new content is stored


def test_write_blob_reports_dedup(tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    f = tmp_path / "f"
    f.write_bytes(b"data")
    sha = hash_bytes(b"data")
    assert store.write_blob(f, sha) is True
    assert store.write_blob(f, sha) is False  # already present
    assert store.has_blob(sha)


def test_snapshots_sorted_and_latest(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="20260101T000000Z")
    store.backup(source, snapshot_id="20260102T000000Z")
    ids = [s.id for s in store.snapshots()]
    assert ids == ["20260101T000000Z", "20260102T000000Z"]
    assert store.latest().id == "20260102T000000Z"  # type: ignore[union-attr]


def test_auto_id_is_unique(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    a = store.backup(source)
    b = store.backup(source)
    assert a.id != b.id


def test_prune_removes_unreferenced(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    store.backup(source, snapshot_id="s1")
    # add an orphan blob that no snapshot references
    orphan = hash_bytes(b"orphan")
    f = tmp_path / "orphan"
    f.write_bytes(b"orphan")
    store.write_blob(f, orphan)
    assert orphan in store.all_blobs()
    removed = store.prune()
    assert orphan in removed and orphan not in store.all_blobs()


def test_backup_rejects_non_directory(tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    f = tmp_path / "f.txt"
    f.write_text("x")
    with pytest.raises(NotADirectoryError):
        store.backup(f)


def test_load_missing_snapshot(tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    with pytest.raises(FileNotFoundError):
        store.load_snapshot("nope")


def test_restore_missing_blob_raises(source: Path, tmp_path: Path) -> None:
    store = Store(tmp_path / "store")
    snap = store.backup(source, snapshot_id="s1")
    store.blob_path(snap.files[0].sha256).unlink()
    with pytest.raises(FileNotFoundError):
        store.restore("s1", tmp_path / "out")


def test_latest_empty(tmp_path: Path) -> None:
    assert Store(tmp_path / "store").latest() is None


def test_hash_file_matches_bytes(tmp_path: Path) -> None:
    f = tmp_path / "f"
    f.write_bytes(b"hello")
    assert hash_file(f) == hash_bytes(b"hello")
