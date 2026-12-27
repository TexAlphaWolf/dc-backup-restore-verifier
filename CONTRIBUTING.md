# Contributing

## Setup

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Checks

```bash
ruff check .
ruff format --check .
mypy
pytest --cov
```

All four must pass. CI runs the same on Python 3.11 to 3.14, on Linux and Windows, runs a disaster-recovery drill in
a container (seed data, back up, restore-verify, catch a corrupted blob), and runs the Docker image end to end.

## Where things live

- Backup/restore and the on-disk format: `src/bverify/store.py`.
- The proofs (restore drill, integrity scan, RPO/RTO): `src/bverify/verify.py`.
- The measurement (fidelity, corruption, dedup, trap): `src/bverify/measure.py`.
- Regenerate the committed results with `bverify measure --out docs/results` (or `tools/run_real.ps1`).

See `docs/architecture.md` for the layering.
