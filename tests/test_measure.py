"""The measurement: fidelity, corruption detection, dedup, trap, and the rendered outputs."""

from __future__ import annotations

from pathlib import Path

from bverify import measure


def test_fidelity(tmp_path: Path) -> None:
    f = measure.fidelity(tmp_path / "w")
    assert f["ok"] and f["fidelity"] == 1.0
    assert f["verified"] == f["files"] == 6 and f["source_mismatches"] == 0


def test_corruption(tmp_path: Path) -> None:
    c = measure.corruption(tmp_path / "w")
    assert c["ok"] and c["integrity_detected"] == 1 and c["verify_caught"]


def test_dedup(tmp_path: Path) -> None:
    d = measure.dedup(tmp_path / "w")
    # the duplicate logo means the first snapshot stores 5 unique blobs for 6 files
    assert d["blobs_after_first"] == 5
    # second snapshot changes one file and adds one -> 2 new blobs
    assert d["new_blobs_second"] == 2
    assert d["unique_blobs"] == 7 and d["file_versions"] == 13
    assert 0 < d["dedup_ratio"] < 1


def test_trap(tmp_path: Path) -> None:
    t = measure.trap(tmp_path / "w")
    assert t["passed"] == t["cases"] == 3 and t["recall"] == 1.0


def test_measure_and_renders(tmp_path: Path) -> None:
    data = measure.measure(tmp_path / "w")
    assert data["bverify"] == "1.0.0"
    head = measure.headline(data)
    assert "fidelity" in head and "dedup" in head and "trap 3/3" in head
    md = measure.to_markdown(data)
    assert "# Measurement" in md and "Restore fidelity" in md
    measure.write(data, tmp_path / "out")
    assert (tmp_path / "out" / "measure.json").exists()
    assert (tmp_path / "out" / "measure.png").stat().st_size > 5000


def test_write_without_figure(tmp_path: Path) -> None:
    data = measure.measure(tmp_path / "w")
    measure.write(data, tmp_path / "out", make_figure=False)
    assert not (tmp_path / "out" / "measure.png").exists()
