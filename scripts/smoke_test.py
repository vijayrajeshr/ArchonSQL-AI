"""End-to-end self-heal & guardrail verification smoke test."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.exceptions import GuardrailError
from src.core.guardrails import validate_sql
from src.db.connector import DatabaseConnector
from src.db.introspector import SchemaIntrospector


def main() -> None:
    # 1. Verify guardrails block destructive & system queries
    for bad_sql in [
        "DROP TABLE orders;",
        "SELECT 1; DROP TABLE orders;",
        "SELECT * FROM information_schema.tables;",
    ]:
        try:
            validate_sql(bad_sql)
            raise AssertionError(f"Expected GuardrailError for: {bad_sql}")
        except GuardrailError:
            pass

    # 2. Verify valid query passes & injects LIMIT
    res = validate_sql("SELECT customer_id, email FROM customers")
    assert "LIMIT 500" in res.sql.upper()

    # 3. Verify DB execution & PII masking
    conn = DatabaseConnector()
    assert conn.health_check(), "Database health check failed"
    qres = conn.execute(res.sql, masked_cols=res.masked_columns_applied)
    assert qres.row_count > 0
    assert "***@" in str(qres.rows[0]["email"])

    # 4. Verify schema introspection
    intro = SchemaIntrospector(conn)
    tables = intro.get_allowed_table_names()
    assert set(tables) >= {"customers", "products", "orders", "order_items"}

    print("Smoke test passed: guardrails, DB execution, PII masking, and introspection OK.")


if __name__ == "__main__":
    main()
