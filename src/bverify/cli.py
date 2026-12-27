"""The bverify command line: back up, restore, verify (restore drill), check integrity, and report RPO/RTO."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from bverify import __version__, report, verify
from bverify.store import Store


def _emit(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def _pick_snapshot(store: Store, snapshot_id: str | None) -> str | None:
    if snapshot_id:
        return snapshot_id
    latest = store.latest()
    return latest.id if latest else None


def cmd_backup(args: argparse.Namespace) -> int:
    if not Path(args.source).is_dir():
        sys.stderr.write(f"source is not a directory: {args.source}\n")
        return 2
    store = Store(args.store)
    before = set(store.all_blobs())
    snap = store.backup(args.source, snapshot_id=args.id)
    new_blobs = len(set(store.all_blobs()) - before)
    print(
        f"snapshot {snap.id}: {len(snap.files)} files, {snap.total_bytes} bytes, "
        f"{new_blobs} new blobs stored (dedup kept the rest)"
    )
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    store = Store(args.store)
    try:
        snap = store.restore(args.snapshot, args.dest)
    except FileNotFoundError as e:
        sys.stderr.write(f"{e}\n")
        return 2
    print(f"restored snapshot {snap.id}: {len(snap.files)} files -> {args.dest}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    store = Store(args.store)
    snapshot = _pick_snapshot(store, args.snapshot)
    if snapshot is None:
        sys.stderr.write("no snapshots to verify\n")
        return 2
    scratch = args.scratch or tempfile.mkdtemp(prefix="bverify-")
    try:
        result = verify.verify_snapshot(store, snapshot, scratch)
    finally:
        if not args.scratch:
            verify.wipe(scratch)
    _emit(report.render_verify(result, args.format), args.out)
    return 0 if result.ok else 1


def cmd_check(args: argparse.Namespace) -> int:
    store = Store(args.store)
    result = verify.integrity_check(store)
    _emit(report.render_integrity(result, args.format), args.out)
    return 0 if result.ok else 1


def cmd_snapshots(args: argparse.Namespace) -> int:
    store = Store(args.store)
    _emit(report.render_snapshots(store.snapshots(), args.format), args.out)
    return 0


def cmd_prune(args: argparse.Namespace) -> int:
    store = Store(args.store)
    removed = store.prune()
    print(f"pruned {len(removed)} unreferenced blob(s)")
    return 0


def cmd_recovery(args: argparse.Namespace) -> int:
    store = Store(args.store)
    snapshot = _pick_snapshot(store, args.snapshot)
    rto_info = None
    verify_ok = True
    if snapshot is not None:
        scratch = tempfile.mkdtemp(prefix="bverify-")
        try:
            v = verify.verify_snapshot(store, snapshot, scratch)
        finally:
            verify.wipe(scratch)
        rto_info = verify.rto(v, args.rto_target)
        verify_ok = v.ok
    rpo_info = verify.rpo(store, args.rpo_target)
    _emit(report.render_recovery(rpo_info, rto_info, args.format), args.out)
    missed = (not rpo_info["met"]) or (rto_info is not None and not rto_info["met"]) or not verify_ok
    return 1 if missed else 0


def cmd_measure(args: argparse.Namespace) -> int:
    from bverify import measure

    data = measure.measure(Path(args.work))
    measure.write(data, Path(args.out), make_figure=not args.no_figure)
    print(measure.headline(data))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bverify", description=__doc__)
    p.add_argument("--version", action="version", version=f"bverify {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("backup", help="snapshot a directory into the store (deduplicated)")
    b.add_argument("source")
    b.add_argument("--store", required=True)
    b.add_argument("--id", help="explicit snapshot id (default: a UTC timestamp)")
    b.set_defaults(func=cmd_backup)

    r = sub.add_parser("restore", help="restore a snapshot to a destination directory")
    r.add_argument("snapshot")
    r.add_argument("--store", required=True)
    r.add_argument("--dest", required=True)
    r.set_defaults(func=cmd_restore)

    v = sub.add_parser("verify", help="restore a snapshot to scratch and verify every byte (restore drill)")
    v.add_argument("snapshot", nargs="?", help="snapshot id (default: the latest)")
    v.add_argument("--store", required=True)
    v.add_argument("--scratch", help="restore here and keep it (default: a temp dir, removed after)")
    v.add_argument("-f", "--format", choices=report.FORMATS, default="text")
    v.add_argument("-o", "--out")
    v.set_defaults(func=cmd_verify)

    c = sub.add_parser("check", help="scan the store for corrupt or missing blobs")
    c.add_argument("--store", required=True)
    c.add_argument("-f", "--format", choices=report.FORMATS, default="text")
    c.add_argument("-o", "--out")
    c.set_defaults(func=cmd_check)

    s = sub.add_parser("snapshots", help="list the snapshots in the store")
    s.add_argument("--store", required=True)
    s.add_argument("-f", "--format", choices=report.FORMATS, default="text")
    s.add_argument("-o", "--out")
    s.set_defaults(func=cmd_snapshots)

    pr = sub.add_parser("prune", help="remove blobs no snapshot references")
    pr.add_argument("--store", required=True)
    pr.set_defaults(func=cmd_prune)

    rec = sub.add_parser("recovery", help="report RPO (snapshot age) and RTO (measured restore time)")
    rec.add_argument("--store", required=True)
    rec.add_argument("--snapshot", help="snapshot to time the restore of (default: the latest)")
    rec.add_argument("--rpo-target", type=float, help="RPO target in seconds")
    rec.add_argument("--rto-target", type=float, help="RTO target in seconds")
    rec.add_argument("-f", "--format", choices=report.FORMATS, default="text")
    rec.add_argument("-o", "--out")
    rec.set_defaults(func=cmd_recovery)

    m = sub.add_parser("measure", help="run the measurement (fidelity, corruption detection, dedup)")
    m.add_argument("--work", default="bench/work", help="scratch working directory for the measurement")
    m.add_argument("--out", default="docs/results")
    m.add_argument("--no-figure", action="store_true")
    m.set_defaults(func=cmd_measure)

    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
