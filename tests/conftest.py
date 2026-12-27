"""Shared test fixtures and paths."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """A small source tree with a duplicate file (to exercise dedup) and a nested directory."""
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (src / "a.txt").write_bytes(b"alpha\n" * 10)
    (src / "sub" / "b.bin").write_bytes(bytes(range(256)) * 4)
    (src / "sub" / "b-copy.bin").write_bytes(bytes(range(256)) * 4)  # identical -> deduplicated
    (src / "c.cfg").write_bytes(b"key = value\n")
    return src
