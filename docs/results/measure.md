# Measurement

bverify 1.0.0.

## Restore fidelity

A dataset is backed up, restored to scratch and re-hashed, and the restored tree is compared with the source. **6 of 6 files verified**, fidelity **100.0%**, **0** mismatches against the source.

## Corruption detection

A stored blob is corrupted on purpose. Integrity scan flagged it: **yes**; the restore drill failed as it should: **yes**.

## Deduplication

Across two snapshots (13 file versions in total, one file changed and one added), the store holds **7 unique blobs** — the second backup added only **2** — a **46.2%** dedup saving.

## Regression trap

**3/3** scenarios behaved correctly (a clean backup verifies, a corrupted blob and a missing blob are both caught).

