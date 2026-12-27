"""Measure bverify: restore fidelity, corruption/missing-blob detection, dedup, and a regression trap."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bverify import __version__, verify
from bverify.store import Store

# Fixed contents so the measurement is deterministic (same hashes, same numbers, every run).
_DATASET: dict[str, bytes] = {
    "app/config.yaml": b"service: api\nreplicas: 3\nlog_level: info\n" * 4,
    "app/app.py": b"def main():\n    return 0\n" * 20,
    "app/static/logo.bin": bytes(range(256)) * 32,
    "app/static/logo-copy.bin": bytes(range(256)) * 32,  # identical content -> deduplicated
    "db/dump.sql": b"INSERT INTO t VALUES (1),(2),(3);\n" * 50,
    "db/schema.sql": b"CREATE TABLE t (id INTEGER PRIMARY KEY);\n" * 3,
}


def make_dataset(root: Path, extra: dict[str, bytes] | None = None) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for rel, data in {**_DATASET, **(extra or {})}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def _fresh(path: Path) -> None:
    verify.wipe(path)
    path.mkdir(parents=True, exist_ok=True)


def fidelity(work: Path) -> dict[str, Any]:
    """Back up a dataset, restore-drill it, and confirm the restored tree matches the source byte for byte."""
    src, store_dir, restored = work / "src", work / "store", work / "restored"
    for d in (src, store_dir, restored):
        _fresh(d)
    make_dataset(src)
    store = Store(store_dir)
    snap = store.backup(src, snapshot_id="fidelity")
    v = verify.verify_snapshot(store, snap.id, work / "scratch")
    store.restore(snap.id, restored)
    source_diff = verify.restore_matches_source(restored, src)
    return {
        "files": v.files,
        "verified": v.verified,
        "fidelity": round(v.fidelity, 4),
        "restore_seconds": round(v.restore_seconds, 4),
        "source_mismatches": len(source_diff),
        "ok": v.ok and not source_diff,
    }


def corruption(work: Path) -> dict[str, Any]:
    """Corrupt a stored blob and confirm both the integrity scan and the restore drill catch it."""
    src, store_dir = work / "csrc", work / "cstore"
    for d in (src, store_dir):
        _fresh(d)
    make_dataset(src)
    store = Store(store_dir)
    snap = store.backup(src, snapshot_id="corruption")
    target = sorted(snap.unique_hashes)[0]
    verify.corrupt_blob(store, target)
    integ = verify.integrity_check(store)
    v = verify.verify_snapshot(store, snap.id, work / "cscratch")
    return {
        "injected": 1,
        "integrity_detected": sum(1 for p in integ.problems if p.kind == "corrupt-blob"),
        "verify_caught": not v.ok,
        "ok": any(p.kind == "corrupt-blob" for p in integ.problems) and not v.ok,
    }


def dedup(work: Path) -> dict[str, Any]:
    """Two snapshots where only one file changes and one is added: the second must store only the new blobs."""
    src, store_dir = work / "dsrc", work / "dstore"
    for d in (src, store_dir):
        _fresh(d)
    make_dataset(src)
    store = Store(store_dir)
    snap1 = store.backup(src, snapshot_id="dedup1")
    blobs_after_1 = len(store.all_blobs())
    (src / "app" / "config.yaml").write_bytes(b"service: api\nreplicas: 5\nlog_level: debug\n" * 4)  # changed
    (src / "db" / "extra.sql").write_bytes(b"INSERT INTO t VALUES (4);\n" * 10)  # added
    snap2 = store.backup(src, snapshot_id="dedup2")
    blobs_after_2 = len(store.all_blobs())
    file_versions = len(snap1.files) + len(snap2.files)
    unique = blobs_after_2
    return {
        "snapshot1_files": len(snap1.files),
        "blobs_after_first": blobs_after_1,
        "new_blobs_second": blobs_after_2 - blobs_after_1,
        "file_versions": file_versions,
        "unique_blobs": unique,
        "dedup_ratio": round(1 - unique / file_versions, 4),
    }


def trap(work: Path) -> dict[str, Any]:
    """Regression scenarios: a clean backup verifies OK; a corrupted and a missing blob are both caught."""
    results: list[tuple[str, bool]] = []

    # clean -> must be OK
    store, snap = _one_snapshot(work / "t_clean")
    results.append(("clean-ok", verify.verify_snapshot(store, snap.id, work / "t_clean_s").ok))

    # corrupt -> must be caught
    store, snap = _one_snapshot(work / "t_corrupt")
    verify.corrupt_blob(store, sorted(snap.unique_hashes)[0])
    caught_c = (not verify.verify_snapshot(store, snap.id, work / "t_corrupt_s").ok) and not verify.integrity_check(
        store
    ).ok
    results.append(("corrupt-caught", caught_c))

    # missing blob -> must be caught
    store, snap = _one_snapshot(work / "t_missing")
    store.blob_path(sorted(snap.unique_hashes)[0]).unlink()
    caught_m = (not verify.verify_snapshot(store, snap.id, work / "t_missing_s").ok) and not verify.integrity_check(
        store
    ).ok
    results.append(("missing-caught", caught_m))

    passed = sum(1 for _, ok in results if ok)
    return {"cases": len(results), "passed": passed, "recall": round(passed / len(results), 4), "detail": dict(results)}


def _one_snapshot(base: Path) -> tuple[Store, Any]:
    src, store_dir = base / "src", base / "store"
    for d in (src, store_dir):
        _fresh(d)
    make_dataset(src)
    store = Store(store_dir)
    return store, store.backup(src, snapshot_id="t")


def measure(work: Path) -> dict[str, Any]:
    verify.wipe(work)
    work.mkdir(parents=True, exist_ok=True)
    data = {
        "bverify": __version__,
        "fidelity": fidelity(work),
        "corruption": corruption(work),
        "dedup": dedup(work),
        "trap": trap(work),
    }
    verify.wipe(work)
    return data


def headline(data: dict[str, Any]) -> str:
    f, c, d, t = data["fidelity"], data["corruption"], data["dedup"], data["trap"]
    return (
        f"fidelity {f['fidelity'] * 100:.1f}% ({f['verified']}/{f['files']} files, {f['source_mismatches']} off); "
        f"corruption caught: {'yes' if c['ok'] else 'NO'}; "
        f"dedup {d['dedup_ratio'] * 100:.1f}% ({d['unique_blobs']} blobs for {d['file_versions']} file versions); "
        f"trap {t['passed']}/{t['cases']}"
    )


def to_markdown(data: dict[str, Any]) -> str:
    f, c, d, t = data["fidelity"], data["corruption"], data["dedup"], data["trap"]
    return (
        "\n".join(
            [
                "# Measurement",
                "",
                f"bverify {data['bverify']}.",
                "",
                "## Restore fidelity",
                "",
                f"A dataset is backed up, restored to scratch and re-hashed, and the restored tree is compared with "
                f"the source. **{f['verified']} of {f['files']} files verified**, fidelity "
                f"**{f['fidelity'] * 100:.1f}%**, "
                f"**{f['source_mismatches']}** mismatches against the source.",
                "",
                "## Corruption detection",
                "",
                f"A stored blob is corrupted on purpose. Integrity scan flagged it: "
                f"**{'yes' if c['integrity_detected'] else 'no'}**; the restore drill failed as it should: "
                f"**{'yes' if c['verify_caught'] else 'no'}**.",
                "",
                "## Deduplication",
                "",
                f"Across two snapshots ({d['file_versions']} file versions in total, one file changed and one added), "
                f"the store holds **{d['unique_blobs']} unique blobs** — the second backup added only "
                f"**{d['new_blobs_second']}** — a **{d['dedup_ratio'] * 100:.1f}%** dedup saving.",
                "",
                "## Regression trap",
                "",
                f"**{t['passed']}/{t['cases']}** scenarios behaved correctly (a clean backup verifies, a corrupted "
                f"blob and a missing blob are both caught).",
                "",
            ]
        )
        + "\n"
    )


def figure(data: dict[str, Any], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    f, d = data["fidelity"], data["dedup"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))

    ax1.bar(["restore\nfidelity"], [f["fidelity"] * 100], color="#16a34a", width=0.5)
    ax1.set_ylim(0, 105)
    ax1.set_ylabel("%")
    ax1.set_title("Restore fidelity")
    ax1.text(0, f["fidelity"] * 100 + 1, f"{f['fidelity'] * 100:.0f}%", ha="center")

    ax2.bar(["file\nversions", "unique\nblobs"], [d["file_versions"], d["unique_blobs"]], color=["#94a3b8", "#2563eb"])
    ax2.set_title(f"Deduplication ({d['dedup_ratio'] * 100:.0f}% saved)")
    ax2.set_ylabel("count")

    fig.suptitle(f"bverify {data['bverify']} — backup verified by restore", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, dpi=120)
    plt.close(fig)


def write(data: dict[str, Any], out_dir: Path, make_figure: bool = True) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "measure.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (out_dir / "measure.md").write_text(to_markdown(data), encoding="utf-8")
    if make_figure:
        figure(data, out_dir / "measure.png")
