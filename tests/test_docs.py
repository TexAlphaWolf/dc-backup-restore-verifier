"""The committed docs agree with the code: README numbers come from measure.json, and measure.md matches."""

from __future__ import annotations

import json
import re

from bverify import measure
from conftest import ROOT

RESULTS = ROOT / "docs" / "results"
M = json.loads((RESULTS / "measure.json").read_text(encoding="utf-8"))
README = re.sub(r"\s+", " ", (ROOT / "README.md").read_text(encoding="utf-8"))


def test_measure_md_is_rendered_from_json() -> None:
    assert (RESULTS / "measure.md").read_text(encoding="utf-8") == measure.to_markdown(M)
    assert (RESULTS / "measure.png").stat().st_size > 5000


def test_version() -> None:
    assert M["bverify"] == "1.0.0"


def test_fidelity_numbers_match_readme() -> None:
    f = M["fidelity"]
    assert f["ok"] and f["fidelity"] == 1.0 and f["verified"] == f["files"] == 6
    assert f["source_mismatches"] == 0
    assert "100% fidelity" in README
    assert f"**{f['verified']} of {f['files']} files verified**" in README
    assert "0 mismatches" in README


def test_corruption_claim_true() -> None:
    assert M["corruption"]["ok"]


def test_dedup_numbers_match_readme() -> None:
    d = M["dedup"]
    assert d["unique_blobs"] == 7 and d["file_versions"] == 13
    assert f"**{d['unique_blobs']} unique blobs**" in README
    assert f"{d['file_versions']} file versions" in README
    assert f"{round(d['dedup_ratio'] * 100):.0f}% saving" in README


def test_trap_numbers_match_readme() -> None:
    t = M["trap"]
    assert t["passed"] == t["cases"] == 3
    assert f"**{t['passed']}/{t['cases']}**" in README


def test_machine_recorded() -> None:
    assert (RESULTS / "machine.txt").read_text(encoding="utf-8").strip()
