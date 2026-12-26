"""Persistent audit store writing to data/audit.db."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from config.settings import get_settings


class AuditLogger:
    """Isolated SQLite audit logger for query_runs."""

    def __init__(self, db_path: str | None = None) -> None:
        settings = get_settings()
        self.db_path = db_path or settings.audit_db_path
        self._ensure_table()

    def _connect(self) -> sqlite3.Connection:
        path = Path(self.db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(path), check_same_thread=False)

    def _ensure_table(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS query_runs (
                    run_id TEXT PRIMARY KEY,
                    question TEXT NOT NULL,
                    dialect TEXT NOT NULL,
                    final_sql TEXT,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL,
                    llm_calls INTEGER NOT NULL,
                    row_count INTEGER NOT NULL,
                    execution_ms INTEGER NOT NULL,
                    created_at TIMESTAMP NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def log_run(
        self,
        *,
        run_id: str,
        question: str,
        dialect: str,
        final_sql: str | None,
        status: str,
        attempts: int,
        llm_calls: int,
        row_count: int,
        execution_ms: int,
    ) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO query_runs (
                    run_id, question, dialect, final_sql, status,
                    attempts, llm_calls, row_count, execution_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    question,
                    dialect,
                    final_sql,
                    status,
                    attempts,
                    llm_calls,
                    row_count,
                    execution_ms,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
        finally:
            conn.close()
