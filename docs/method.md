# Method

bverify is measured four ways, all deterministic and reproducible with `tools/run_real.ps1` (or `bverify measure`).
The dataset has fixed contents, so every run produces the same hashes and the same numbers.

## 1. Restore fidelity

A dataset is backed up, then restored into a scratch directory and **re-hashed on disk**, and the restored tree is
also compared file by file against the original source. This is the core claim — that a restore reproduces the
source exactly — measured at the file level: how many files came back byte-identical, and how many differ from the
source. A real restore drill, not a manifest self-check.

## 2. Corruption detection

A stored blob is overwritten with different bytes. Both defences must react: the **integrity scan** re-hashes every
blob and flags the one whose content no longer matches its name, and the **restore drill** fails because the file it
writes out no longer hashes to the value in the manifest. Silent bit-rot is exactly what a backup must not hide.

## 3. Deduplication

Two snapshots are taken with one file changed and one added between them. Because files are stored by content hash,
the second backup stores only the genuinely new blobs. The measurement reports the unique blob count against the
total number of file versions across both snapshots, and the resulting space saving.

## 4. Regression trap

Three scenarios, each on a fresh store: a clean backup must verify OK, a corrupted blob must be caught, and a missing
blob must be caught. A regression in any check turns the trap red.

## The live drill

Separately from the numbers, the `lab/` image runs a disaster-recovery drill end to end: it seeds application data
including a real SQLite database and its dump, backs it up, proves the backup with a restore drill, reports RPO/RTO,
then corrupts a stored blob and confirms the integrity scan catches it. CI runs this on every push; the same drill
runs on the user's machine via `tools/run_real.ps1`.

## RPO and RTO

**RPO** (Recovery Point Objective) is the age of the most recent snapshot — how much data you would lose if you had
to recover now — checked against a target. **RTO** (Recovery Time Objective) is the measured wall-clock time of the
restore drill, checked against a target. RTO is machine-dependent, so the committed number comes from the reference
machine (`docs/results/machine.txt`); fidelity, dedup and detection are machine-independent.
