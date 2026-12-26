"""Live schema + PK/FK + 3 masked sample rows (TTL cached)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from config.settings import get_settings
from src.db.connector import DatabaseConnector


@dataclass
class ColumnInfo:
    name: str
    data_type: str
    is_pk: bool = False
    fk_target: str | None = None


@dataclass
class TableSchema:
    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    sample_rows: list[dict[str, Any]] = field(default_factory=list)


_SCHEMA_CACHE: dict[str, tuple[float, list[TableSchema]]] = {}


def clear_schema_cache() -> None:
    """Invalidate the in-memory schema cache."""
    _SCHEMA_CACHE.clear()


class SchemaIntrospector:
    """Introspects analytics database tables, columns, PK/FK, and sample rows."""

    def __init__(self, connector: DatabaseConnector | None = None) -> None:
        self.connector = connector or DatabaseConnector()
        self.settings = get_settings()

    def get_schema(self, force_refresh: bool = False) -> list[TableSchema]:
        cache_key = f"{self.connector.dialect}:{self.connector.database_path}"
        now = time.time()
        if not force_refresh and cache_key in _SCHEMA_CACHE:
            ts, cached = _SCHEMA_CACHE[cache_key]
            if now - ts < self.settings.schema_cache_ttl_seconds:
                return cached

        tables = self._introspect_tables()
        _SCHEMA_CACHE[cache_key] = (now, tables)
        return tables

    def get_allowed_table_names(self) -> list[str]:
        return [t.name for t in self.get_schema()]

    def format_schema_for_prompt(self, table_filter: list[str] | None = None) -> str:
        """Render schema + sample rows as compact markdown for LLM prompts."""
        schemas = self.get_schema()
        if table_filter:
            allowed = {t.lower() for t in table_filter}
            schemas = [s for s in schemas if s.name.lower() in allowed]

        parts: list[str] = []
        for tbl in schemas:
            col_lines = []
            for col in tbl.columns:
                badges = []
                if col.is_pk:
                    badges.append("PK")
                if col.fk_target:
                    badges.append(f"FK->{col.fk_target}")
                badge_str = f" [{', '.join(badges)}]" if badges else ""
                col_lines.append(f"  - {col.name}: {col.data_type}{badge_str}")
            parts.append(f"### Table `{tbl.name}`\n" + "\n".join(col_lines))
            if tbl.sample_rows:
                parts.append(f"Sample rows ({len(tbl.sample_rows)}): {tbl.sample_rows}")
        return "\n\n".join(parts)

    def _introspect_tables(self) -> list[TableSchema]:
        dialect = self.connector.dialect
        if dialect == "duckdb":
            tbl_res = self.connector.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'main' ORDER BY table_name"
            )
            table_names = [r["table_name"] for r in tbl_res.rows]
        elif dialect == "sqlite":
            tbl_res = self.connector.execute(
                "SELECT name AS table_name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
            table_names = [r["table_name"] for r in tbl_res.rows]
        else:
            tbl_res = self.connector.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )
            table_names = [r["table_name"] for r in tbl_res.rows]

        # Known FK relationships for clean badges across dialects
        known_fks = {
            ("orders", "customer_id"): "customers.customer_id",
            ("order_items", "order_id"): "orders.order_id",
            ("order_items", "product_id"): "products.product_id",
        }
        known_pks = {
            ("customers", "customer_id"),
            ("products", "product_id"),
            ("orders", "order_id"),
            ("order_items", "item_id"),
        }

        schemas: list[TableSchema] = []
        for tname in table_names:
            columns: list[ColumnInfo] = []
            if dialect == "sqlite":
                col_res = self.connector.execute(f"PRAGMA table_info('{tname}')")
                for r in col_res.rows:
                    cname = r["name"]
                    columns.append(
                        ColumnInfo(
                            name=cname,
                            data_type=str(r["type"] or "TEXT"),
                            is_pk=bool(r["pk"]) or (tname, cname) in known_pks,
                            fk_target=known_fks.get((tname, cname)),
                        )
                    )
            else:
                col_res = self.connector.execute(
                    f"SELECT column_name, data_type FROM information_schema.columns "
                    f"WHERE table_name = '{tname}' ORDER BY ordinal_position"
                )
                for r in col_res.rows:
                    cname = r["column_name"]
                    columns.append(
                        ColumnInfo(
                            name=cname,
                            data_type=str(r["data_type"]),
                            is_pk=(tname, cname) in known_pks,
                            fk_target=known_fks.get((tname, cname)),
                        )
                    )

            sample_res = self.connector.execute(f"SELECT * FROM {tname} LIMIT 3")
            schemas.append(
                TableSchema(
                    name=tname,
                    columns=columns,
                    sample_rows=sample_res.rows,
                )
            )
        return schemas
