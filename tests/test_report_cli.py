"""Report renderers and the command-line interface."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bverify import report, verify
from bverify.cli import main
from bverify.model import FileProblem, IntegrityResult, Snapshot, VerifyResult
from bverify.store import Store


def test_snapshot_renderers() -> None:
    snaps = [Snapshot(id="s1", time="2026-01-01T00:00:00+00:00", source="/x")]
    assert "s1" in report.render_snapshots(snaps, "text")
    assert json.loads(report.render_snapshots(snaps, "json"))[0]["id"] == "s1"
    assert report.render_snapshots(snaps, "markdown").startswith("# Snapshots")
    assert "no snapshots" in report.render_snapshots([], "text")


def test_verify_renderers() -> None:
    ok = VerifyResult(snapshot_id="s1", files=2, verified=2)
    assert "OK" in report.render_verify(ok, "text")
    assert json.loads(report.render_verify(ok, "json"))["ok"] is True
    bad = VerifyResult(snapshot_id="s1", files=2, verified=1, problems=[FileProblem("a", "corrupt-blob", "x")])
    assert "PROBLEM" in report.render_verify(bad, "text")
    assert "problem" in report.render_verify(bad, "markdown")


def test_integrity_renderers() -> None:
    ok = IntegrityResult(blobs=3, ok_blobs=3)
    assert "3/3" in report.render_integrity(ok, "text")
    bad = IntegrityResult(blobs=3, ok_blobs=2, problems=[FileProblem("deadbeef", "corrupt-blob", "x")])
    assert json.loads(report.render_integrity(bad, "json"))["ok"] is False
    assert "problem" in report.render_integrity(bad, "markdown")


def test_recovery_renderer() -> None:
    rpo = {"latest": "s1", "age_seconds": 12.0, "target_seconds": 60, "met": True}
    rto = {"restore_seconds": 0.1, "target_seconds": 5, "met": True, "verified": True}
    assert "RPO" in report.render_recovery(rpo, rto, "text")
    assert json.loads(report.render_recovery(rpo, rto, "json"))["rpo"]["latest"] == "s1"
    assert "no snapshots" in report.render_recovery({"latest": None, "age_seconds": None, "met": False}, None, "text")


def test_cli_full_cycle(source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    store_dir = str(tmp_path / "store")
    assert main(["backup", str(source), "--store", store_dir, "--id", "s1"]) == 0
    assert main(["snapshots", "--store", store_dir]) == 0
    assert main(["verify", "--store", store_dir]) == 0  # latest
    assert main(["verify", "s1", "--store", store_dir, "-f", "json"]) == 0
    assert main(["check", "--store", store_dir]) == 0
    assert main(["recovery", "--store", store_dir, "--rto-target", "3600", "--rpo-target", "86400"]) == 0
    assert main(["restore", "s1", "--store", store_dir, "--dest", str(tmp_path / "out")]) == 0
    assert main(["prune", "--store", store_dir]) == 0


def test_cli_verify_fails_on_corruption(source: Path, tmp_path: Path) -> None:
    store_dir = str(tmp_path / "store")
    main(["backup", str(source), "--store", store_dir, "--id", "s1"])
    store = Store(store_dir)
    snap = store.load_snapshot("s1")
    verify.corrupt_blob(store, sorted(snap.unique_hashes)[0])
    assert main(["verify", "s1", "--store", store_dir]) == 1
    assert main(["check", "--store", store_dir]) == 1


def test_cli_scratch_kept(source: Path, tmp_path: Path) -> None:
    store_dir = str(tmp_path / "store")
    main(["backup", str(source), "--store", store_dir, "--id", "s1"])
    scratch = tmp_path / "kept"
    assert main(["verify", "s1", "--store", store_dir, "--scratch", str(scratch)]) == 0
    assert (scratch / "a.txt").exists()  # scratch kept when given explicitly


def test_cli_error_paths(tmp_path: Path) -> None:
    store_dir = str(tmp_path / "store")
    f = tmp_path / "file.txt"
    f.write_text("x")
    assert main(["backup", str(f), "--store", store_dir]) == 2  # not a directory
    assert main(["verify", "--store", store_dir]) == 2  # no snapshots
    assert main(["restore", "nope", "--store", store_dir, "--dest", str(tmp_path / "o")]) == 2


def test_cli_recovery_missed_target(source: Path, tmp_path: Path) -> None:
    store_dir = str(tmp_path / "store")
    main(["backup", str(source), "--store", store_dir, "--id", "s1"])
    assert main(["recovery", "--store", store_dir, "--rto-target", "-1"]) == 1  # impossible RTO target


def test_cli_recovery_empty_store(tmp_path: Path) -> None:
    # no snapshots -> RPO cannot be met, so recovery reports a miss
    assert main(["recovery", "--store", str(tmp_path / "store")]) == 1


def test_cli_writes_output_file(source: Path, tmp_path: Path) -> None:
    store_dir = str(tmp_path / "store")
    main(["backup", str(source), "--store", store_dir, "--id", "s1"])
    out = tmp_path / "verify.json"
    main(["verify", "s1", "--store", store_dir, "-f", "json", "-o", str(out)])
    assert json.loads(out.read_text(encoding="utf-8"))["ok"] is True
