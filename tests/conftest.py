"""Shared pytest fixtures for Archon SQL."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db.connector import DatabaseConnector
from src.db.introspector import SchemaIntrospector, clear_schema_cache
from src.db.query_log import AuditLogger


@pytest.fixture()
def temp_duckdb(tmp_path: Path) -> DatabaseConnector:
    db_file = tmp_path / "test_archon.db"
    schema_sql = (ROOT / "db" / "init" / "001_schema.sql").read_text(encoding="utf-8")
    seed_sql = (ROOT / "db" / "init" / "002_seed.sql").read_text(encoding="utf-8")

    conn = sqlite3.connect(str(db_file))
    conn.executescript(schema_sql)
    conn.executescript(seed_sql)
    conn.commit()
    conn.close()

    clear_schema_cache()
    return DatabaseConnector(dialect="sqlite", database_path=str(db_file))


@pytest.fixture()
def temp_introspector(temp_duckdb: DatabaseConnector) -> SchemaIntrospector:
    return SchemaIntrospector(temp_duckdb)


@pytest.fixture()
def temp_audit_logger(tmp_path: Path) -> AuditLogger:
    return AuditLogger(db_path=str(tmp_path / "test_audit.db"))
