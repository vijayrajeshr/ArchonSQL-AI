"""Unified DuckDB / SQLite / PostgreSQL adapter + timeout guard."""

from __future__ import annotations

import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from config.settings import get_settings
from src.core.exceptions import ExecutionError
from src.core.guardrails import mask_pii_value


@dataclass
class QueryResult:
    """Structured result of a database query."""

    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    execution_ms: int


class DatabaseConnector:
    """Unified read-only/analytics connector for DuckDB, SQLite, and PostgreSQL."""

    def __init__(
        self,
        dialect: str | None = None,
        database_path: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        self.dialect = (dialect or settings.db_dialect).lower()
        self.database_path = database_path or settings.database_path
        self.timeout_seconds = timeout_seconds or settings.query_timeout_seconds
        self.masked_columns = settings.masked_columns_set

    def _connect(self) -> Any:
        if self.dialect == "duckdb":
            path = Path(self.database_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            return duckdb.connect(str(path), read_only=False)
        if self.dialect == "sqlite":
            raw_path = self.database_path.replace("sqlite:///", "")
            path = Path(raw_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            return sqlite3.connect(str(path), check_same_thread=False)
        if self.dialect == "postgresql":
            import psycopg

            return psycopg.connect(self.database_path)
        raise ExecutionError(f"Unsupported database dialect: {self.dialect}")

    def health_check(self) -> bool:
        """Return True if database connection succeeds."""
        try:
            res = self.execute("SELECT 1 AS ok")
            return res.row_count == 1
        except Exception:
            return False

    def execute(
        self,
        sql: str,
        masked_cols: list[str] | None = None,
    ) -> QueryResult:
        """Execute SQL with timeout protection and optional PII masking."""
        start = time.perf_counter()

        def _run() -> tuple[list[str], list[tuple[Any, ...]]]:
            conn = self._connect()
            try:
                if self.dialect == "duckdb":
                    cur = conn.execute(sql)
                    cols = [d[0] for d in cur.description] if cur.description else []
                    data = cur.fetchall()
                    return cols, data
                cur = conn.cursor()
                cur.execute(sql)
                cols = [d[0] for d in cur.description] if cur.description else []
                data = cur.fetchall()
                return cols, data
            finally:
                conn.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_run)
            try:
                columns, raw_rows = future.result(timeout=self.timeout_seconds)
            except FuturesTimeoutError as exc:
                raise ExecutionError(
                    f"Query timed out after {self.timeout_seconds}s."
                ) from exc
            except Exception as exc:
                raise ExecutionError(str(exc)) from exc

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        masked_col_names = {
            m.split(".")[-1].lower() for m in (masked_cols or [])
        }
        # Also mask any column matching settings.masked_columns_set
        for m in self.masked_columns:
            masked_col_names.add(m.split(".")[-1].lower())

        rows: list[dict[str, Any]] = []
        for row in raw_rows:
            record: dict[str, Any] = {}
            for col_name, val in zip(columns, row):
                if col_name.lower() in masked_col_names:
                    record[col_name] = mask_pii_value(val)
                else:
                    record[col_name] = val
            rows.append(record)

        return QueryResult(
            columns=columns,
            rows=rows,
            row_count=len(rows),
            execution_ms=elapsed_ms,
        )
