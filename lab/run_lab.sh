#!/usr/bin/env bash
# The disaster-recovery drill, inside the lab container: seed application data (with a SQLite DB), back it up,
# prove the backup by restoring and verifying it, then corrupt a stored blob and show the checks catch it.
set -euo pipefail

RUN="${RUN:-run1}"
OUT="/out/${RUN}"
STORE="${OUT}/store"
DATA="/work/appdata"
mkdir -p "$OUT"
rm -rf "$DATA" "$STORE"

echo "== seed application data =="
python3 /lab/seed.py "$DATA"

echo "== back it up =="
bverify backup "$DATA" --store "$STORE" --id "$RUN"

echo "== prove the backup: restore drill + integrity + RPO/RTO =="
bverify verify "$RUN" --store "$STORE" -f json -o "$OUT/verify-before.json"
bverify verify "$RUN" --store "$STORE"
bverify check --store "$STORE" -f json -o "$OUT/integrity-before.json"
bverify recovery --store "$STORE" --rto-target 30 -f json -o "$OUT/recovery.json" || true

echo "== now corrupt a stored blob and confirm the checks catch it =="
python3 - "$STORE" <<'PY'
import sys, os, pathlib
store = pathlib.Path(sys.argv[1]) / "blobs"
blob = sorted(p for p in store.rglob("*") if p.is_file())[0]
blob.write_bytes(b"CORRUPTED")
print("corrupted blob", blob.name)
PY
bverify check --store "$STORE" -f json -o "$OUT/integrity-after.json" || true
bverify check --store "$STORE" || true

echo "== wrote $OUT =="
