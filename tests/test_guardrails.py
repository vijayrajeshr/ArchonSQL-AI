"""AST safety, system-table block, multi-stmt & PII masking tests."""

import pytest

from src.core.exceptions import GuardrailError
from src.core.guardrails import mask_pii_value, validate_sql


def test_blocks_multi_statement():
    with pytest.raises(GuardrailError, match="single-statement"):
        validate_sql("SELECT 1; DROP TABLE orders;")


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE orders",
        "DELETE FROM orders WHERE order_id = 101",
        "UPDATE customers SET name = 'x'",
        "INSERT INTO products VALUES (99, 'X', 'X', 'X', 1.0, TRUE)",
        "ALTER TABLE orders ADD COLUMN foo TEXT",
        "CREATE TABLE evil (id INT)",
    ],
)
def test_blocks_destructive_statements(bad_sql: str):
    with pytest.raises(GuardrailError):
        validate_sql(bad_sql)


@pytest.mark.parametrize(
    "sys_sql",
    [
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM duckdb_settings()",
        "SELECT * FROM query_runs",
    ],
)
def test_blocks_system_and_audit_tables(sys_sql: str):
    with pytest.raises(GuardrailError):
        validate_sql(sys_sql)


def test_blocks_unlisted_table():
    with pytest.raises(GuardrailError, match="not in the allowed"):
        validate_sql("SELECT * FROM secret_users")


def test_injects_and_clamps_limit():
    res_no_limit = validate_sql("SELECT * FROM products", max_rows=100)
    assert "LIMIT 100" in res_no_limit.sql.upper()

    res_high_limit = validate_sql("SELECT * FROM products LIMIT 9999", max_rows=250)
    assert "LIMIT 250" in res_high_limit.sql.upper()


def test_allows_cte_with_allowed_tables():
    sql = "WITH paid AS (SELECT * FROM orders WHERE status = 'paid') SELECT COUNT(*) FROM paid"
    res = validate_sql(sql)
    assert "orders" in res.referenced_tables


def test_pii_masking():
    assert mask_pii_value("jane.doe@example.com") == "j***@example.com"
    res = validate_sql("SELECT name, email FROM customers")
    assert "customers.email" in res.masked_columns_applied
