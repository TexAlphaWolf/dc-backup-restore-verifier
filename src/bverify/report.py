"""Rendering: snapshots, a verify result, an integrity result, and the RPO/RTO summary, as text, JSON or markdown."""

from __future__ import annotations

import json
from typing import Any

from bverify import __version__
from bverify.model import IntegrityResult, Snapshot, VerifyResult

FORMATS = ("text", "json", "markdown")


def snapshots_text(snaps: list[Snapshot]) -> str:
    if not snaps:
        return "no snapshots\n"
    lines = [f"{s.id}  {s.time}  {len(s.files)} files  {s.total_bytes} bytes" for s in snaps]
    return "\n".join(lines) + "\n"


def snapshots_json(snaps: list[Snapshot]) -> str:
    return (
        json.dumps(
            [{"id": s.id, "time": s.time, "files": len(s.files), "bytes": s.total_bytes} for s in snaps], indent=2
        )
        + "\n"
    )


def render_snapshots(snaps: list[Snapshot], fmt: str) -> str:
    if fmt == "json":
        return snapshots_json(snaps)
    if fmt == "markdown":
        out = ["# Snapshots", "", "| Snapshot | Time | Files | Bytes |", "|---|---|---:|---:|"]
        out += [f"| {s.id} | {s.time} | {len(s.files)} | {s.total_bytes} |" for s in snaps]
        return "\n".join(out) + "\n"
    return snapshots_text(snaps)


def verify_text(v: VerifyResult) -> str:
    head = f"snapshot {v.snapshot_id}: {v.verified}/{v.files} files verified in {v.restore_seconds:.3f}s"
    if v.ok:
        return head + " — OK\n"
    lines = [head + f" — {len(v.problems)} PROBLEM(S)"]
    lines += [f"  {p.kind}: {p.path} ({p.detail})" if p.detail else f"  {p.kind}: {p.path}" for p in v.problems]
    return "\n".join(lines) + "\n"


def verify_json(v: VerifyResult) -> str:
    return (
        json.dumps(
            {
                "snapshot": v.snapshot_id,
                "files": v.files,
                "verified": v.verified,
                "fidelity": round(v.fidelity, 4),
                "restore_seconds": round(v.restore_seconds, 4),
                "ok": v.ok,
                "problems": [{"path": p.path, "kind": p.kind, "detail": p.detail} for p in v.problems],
            },
            indent=2,
        )
        + "\n"
    )


def render_verify(v: VerifyResult, fmt: str) -> str:
    if fmt == "json":
        return verify_json(v)
    if fmt == "markdown":
        status = "OK" if v.ok else f"{len(v.problems)} problem(s)"
        out = [
            f"# Verify {v.snapshot_id}",
            "",
            f"- {v.verified}/{v.files} files verified in {v.restore_seconds:.3f}s — **{status}**",
        ]
        if v.problems:
            out += ["", "| Path | Problem | Detail |", "|---|---|---|"]
            out += [f"| {p.path} | {p.kind} | {p.detail} |" for p in v.problems]
        return "\n".join(out) + "\n"
    return verify_text(v)


def integrity_text(r: IntegrityResult) -> str:
    head = f"integrity: {r.ok_blobs}/{r.blobs} blobs OK"
    if r.ok:
        return head + "\n"
    lines = [head + f" — {len(r.problems)} PROBLEM(S)"]
    lines += [f"  {p.kind}: {p.path} ({p.detail})" for p in r.problems]
    return "\n".join(lines) + "\n"


def render_integrity(r: IntegrityResult, fmt: str) -> str:
    if fmt == "json":
        return (
            json.dumps(
                {
                    "blobs": r.blobs,
                    "ok_blobs": r.ok_blobs,
                    "ok": r.ok,
                    "problems": [{"path": p.path, "kind": p.kind, "detail": p.detail} for p in r.problems],
                },
                indent=2,
            )
            + "\n"
        )
    if fmt == "markdown":
        status = "OK" if r.ok else f"{len(r.problems)} problem(s)"
        out = [f"# Integrity — **{status}**", "", f"- {r.ok_blobs}/{r.blobs} blobs verified"]
        if r.problems:
            out += ["", "| Blob | Problem | Detail |", "|---|---|---|"]
            out += [f"| {p.path[:16]} | {p.kind} | {p.detail} |" for p in r.problems]
        return "\n".join(out) + "\n"
    return integrity_text(r)


def render_recovery(rpo_info: dict[str, Any], rto_info: dict[str, Any] | None, fmt: str) -> str:
    payload = {"tool": f"bverify {__version__}", "rpo": rpo_info, "rto": rto_info}
    if fmt == "json":
        return json.dumps(payload, indent=2) + "\n"
    age = rpo_info.get("age_seconds")
    lines = [
        f"RPO: latest snapshot {rpo_info.get('latest')}, age {age:.1f}s" if age is not None else "RPO: no snapshots"
    ]
    if rpo_info.get("target_seconds") is not None:
        lines[-1] += f" (target {rpo_info['target_seconds']}s, {'met' if rpo_info['met'] else 'MISSED'})"
    if rto_info is not None:
        lines.append(
            f"RTO: restore {rto_info['restore_seconds']}s"
            + (
                f" (target {rto_info['target_seconds']}s, {'met' if rto_info['met'] else 'MISSED'})"
                if rto_info.get("target_seconds") is not None
                else ""
            )
        )
    return "\n".join(lines) + "\n"
