"""The data model: a file entry, a snapshot manifest, and the results of a verify or integrity check."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class FileEntry:
    """One file in a snapshot: its path relative to the backup root, content hash, size and mode."""

    path: str
    sha256: str
    size: int
    mode: int
    mtime: float

    def to_dict(self) -> dict[str, object]:
        return {"path": self.path, "sha256": self.sha256, "size": self.size, "mode": self.mode, "mtime": self.mtime}

    @staticmethod
    def from_dict(d: dict[str, Any]) -> FileEntry:
        return FileEntry(
            path=str(d["path"]),
            sha256=str(d["sha256"]),
            size=int(d["size"]),
            mode=int(d["mode"]),
            mtime=float(d["mtime"]),
        )


@dataclass(slots=True)
class Snapshot:
    """A point-in-time backup of a source tree: an id, when it was taken, the source, and its files."""

    id: str
    time: str  # ISO 8601 UTC
    source: str
    files: list[FileEntry] = field(default_factory=list)

    @property
    def total_bytes(self) -> int:
        return sum(f.size for f in self.files)

    @property
    def unique_hashes(self) -> set[str]:
        return {f.sha256 for f in self.files}

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "time": self.time,
            "source": self.source,
            "files": [f.to_dict() for f in self.files],
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> Snapshot:
        files = [FileEntry.from_dict(x) for x in d.get("files", [])]
        return Snapshot(id=str(d["id"]), time=str(d["time"]), source=str(d["source"]), files=files)


@dataclass(slots=True)
class FileProblem:
    """A single thing wrong with a restored or stored file."""

    path: str
    kind: str  # "missing-blob", "corrupt-blob", "hash-mismatch", "size-mismatch", "missing-file", "extra-file"
    detail: str = ""


@dataclass(slots=True)
class VerifyResult:
    """The outcome of restoring a snapshot and comparing it byte for byte against its manifest."""

    snapshot_id: str
    files: int = 0
    verified: int = 0
    problems: list[FileProblem] = field(default_factory=list)
    restore_seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return not self.problems and self.verified == self.files

    @property
    def fidelity(self) -> float:
        return self.verified / self.files if self.files else 1.0


@dataclass(slots=True)
class IntegrityResult:
    """The outcome of scanning the store's blobs for corruption or absence."""

    blobs: int = 0
    ok_blobs: int = 0
    problems: list[FileProblem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems
