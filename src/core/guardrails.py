"""sqlglot AST validator (single-stmt, allowlist, LIMIT, PII mask)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import sqlglot
from sqlglot import exp

from src.core.exceptions import GuardrailError

_DIALECT_MAP = {
    "duckdb": "duckdb",
    "sqlite": "sqlite",
    "postgresql": "postgres",
    "postgres": "postgres",
}

_BLOCKED_FUNCTIONS = {
    "duckdb_settings",
    "duckdb_databases",
    "duckdb_tables",
    "duckdb_columns",
    "sqlite_master",
    "sqlite_schema",
    "pragma_table_info",
}


@dataclass(frozen=True)
class GuardrailResult:
    """Validated and normalized SQL plus metadata."""

    sql: str
    referenced_tables: list[str]
    masked_columns_applied: list[str]


def mask_pii_value(value: object) -> object:
    """Mask an email or string PII value (e.g. j***@example.com)."""
    if value is None:
        return None
    text = str(value)
    if "@" in text:
        local, domain = text.split("@", 1)
        prefix = local[0] if local else "*"
        return f"{prefix}***@{domain}"
    if len(text) <= 2:
        return "*" * len(text)
    return f"{text[0]}***{text[-1]}"


def _normalize_dialect(dialect: str) -> str:
    return _DIALECT_MAP.get(dialect.lower(), "duckdb")


def validate_sql(
    sql: str,
    dialect: str = "duckdb",
    allowed_tables: Iterable[str] = ("customers", "products", "orders", "order_items"),
    blocked_schemas: Iterable[str] = (
        "information_schema",
        "pg_catalog",
        "sys",
        "duckdb_settings",
    ),
    max_rows: int = 500,
    masked_columns: Iterable[str] = ("customers.email",),
) -> GuardrailResult:
    """Parse SQL with sqlglot and enforce all read-only & safety guardrails."""
    if not sql or not sql.strip():
        raise GuardrailError("Empty SQL query.")

    sg_dialect = _normalize_dialect(dialect)
    try:
        statements = sqlglot.parse(sql, read=sg_dialect)
    except sqlglot.errors.ParseError as exc:
        raise GuardrailError(f"SQL syntax error: {exc}") from exc

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise GuardrailError(
            f"Only single-statement queries are allowed (found {len(statements)})."
        )

    tree = statements[0]

    # Must be SELECT or WITH (CTE wrapping SELECT)
    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery)):
        raise GuardrailError(
            f"Only read-only SELECT/WITH queries are allowed (got {type(tree).__name__})."
        )

    # Reject any nested DML/DDL/command nodes anywhere in AST
    forbidden_types = (
        exp.Drop,
        exp.Delete,
        exp.Insert,
        exp.Update,
        exp.Create,
        exp.Alter,
        exp.Command,
        exp.Attach,
        exp.Detach,
        exp.Copy,
        exp.Pragma,
    )
    for node in tree.walk():
        if isinstance(node, forbidden_types):
            raise GuardrailError(
                f"Forbidden SQL operation detected: {type(node).__name__}."
            )
        if isinstance(node, exp.Anonymous) and node.name.lower() in _BLOCKED_FUNCTIONS:
            raise GuardrailError(
                f"Access to system function '{node.name}' is blocked."
            )

    allowed_set = {t.lower() for t in allowed_tables}
    blocked_schema_set = {s.lower() for s in blocked_schemas}

    # Collect CTE names so we don't mistake a CTE alias for a physical table
    cte_names = {
        cte.alias_or_name.lower()
        for cte in tree.find_all(exp.CTE)
        if cte.alias_or_name
    }

    referenced_tables: list[str] = []
    for table in tree.find_all(exp.Table):
        schema_name = (table.db or "").lower()
        table_name = (table.name or "").lower()

        if schema_name in blocked_schema_set or table_name in blocked_schema_set:
            raise GuardrailError(
                f"Access to system schema/table '{schema_name or table_name}' is blocked."
            )
        if table_name in {"query_runs", "audit"}:
            raise GuardrailError("Access to isolated audit store is blocked.")

        if table_name and table_name not in cte_names:
            if table_name not in allowed_set:
                raise GuardrailError(
                    f"Table '{table_name}' is not in the allowed analytics schema."
                )
            if table_name not in referenced_tables:
                referenced_tables.append(table_name)

    # Inject or clamp LIMIT <= max_rows on the outermost Select
    if isinstance(tree, exp.Select):
        limit_node = tree.args.get("limit")
        if limit_node is None:
            tree.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
        else:
            expr = limit_node.expression
            if isinstance(expr, exp.Literal) and expr.is_int:
                val = int(expr.this)
                if val > max_rows or val <= 0:
                    limit_node.set("expression", exp.Literal.number(max_rows))
            else:
                limit_node.set("expression", exp.Literal.number(max_rows))

    masked_set = {c.lower() for c in masked_columns}
    masked_applied: list[str] = []
    for col in tree.find_all(exp.Column):
        col_name = col.name.lower()
        tbl_name = (col.table or "").lower()
        for m in masked_set:
            m_tbl, _, m_col = m.partition(".")
            if col_name == m_col and (not tbl_name or tbl_name == m_tbl or m_tbl in referenced_tables):
                if m not in masked_applied:
                    masked_applied.append(m)

    normalized_sql = tree.sql(dialect=sg_dialect)
    return GuardrailResult(
        sql=normalized_sql,
        referenced_tables=referenced_tables,
        masked_columns_applied=masked_applied,
    )
