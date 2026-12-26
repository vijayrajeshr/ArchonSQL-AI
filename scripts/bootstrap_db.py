"""Initialize schema and deterministic seed data for SQLite."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.settings import get_settings


def bootstrap() -> None:
    settings = get_settings()
    schema_sql = (ROOT / "db" / "init" / "001_schema.sql").read_text(encoding="utf-8")
    seed_sql = (ROOT / "db" / "init" / "002_seed.sql").read_text(encoding="utf-8")

    raw_path = settings.database_path.replace("sqlite:///", "")
    db_path = ROOT / raw_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(schema_sql)
        conn.executescript(seed_sql)
        conn.commit()
    finally:
        conn.close()
    print(f"Bootstrapped SQLite at {db_path}")


if __name__ == "__main__":
    bootstrap()
