"""Seed a throwaway "application data" directory for the lab: some config/code plus a SQLite database and its dump."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


def seed(root: Path) -> None:
    (root / "app").mkdir(parents=True, exist_ok=True)
    (root / "db").mkdir(parents=True, exist_ok=True)
    (root / "app" / "config.yaml").write_text("service: orders\nreplicas: 3\n", encoding="utf-8")
    (root / "app" / "server.py").write_text("def handler():\n    return 'ok'\n" * 10, encoding="utf-8")

    db_path = root / "db" / "app.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, item TEXT, qty INTEGER)")
    con.executemany("INSERT INTO orders (item, qty) VALUES (?, ?)", [(f"item-{i}", i) for i in range(1, 51)])
    con.commit()
    (root / "db" / "app.sql").write_text("\n".join(con.iterdump()), encoding="utf-8")
    con.close()
    print(f"seeded {sum(1 for _ in root.rglob('*') if _.is_file())} files under {root}")


if __name__ == "__main__":
    seed(Path(sys.argv[1] if len(sys.argv) > 1 else "/work/appdata"))
