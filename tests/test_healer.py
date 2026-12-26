"""Mocked multi-attempt & 0-row self-heal tests."""

from src.agents.graph import run_archon_query


class _MockLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]


def test_self_heals_column_error(temp_duckdb, temp_introspector, temp_audit_logger):
    llm = _MockLLM(
        [
            '{"intent": "aggregation", "relevant_tables": ["products", "order_items"], "is_followup": false}',
            "SELECT p.category, SUM(oi.nonexistent_col) AS rev FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.category",
            "SELECT p.category, ROUND(SUM(oi.quantity * oi.unit_price), 2) AS rev FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.category ORDER BY rev DESC",
            '{"summary": "Electronics led revenue.", "chart_spec": {"type": "bar", "title": "Revenue", "x": "category", "y": "rev"}}',
        ]
    )

    state = run_archon_query(
        "Revenue by category",
        llm=llm,
        connector=temp_duckdb,
        introspector=temp_introspector,
        audit_logger=temp_audit_logger,
    )

    assert state["status"] == "succeeded"
    assert state["attempts"] == 2
    assert len(state["attempt_trace"]) == 2
    assert state["attempt_trace"][0]["error"] is not None
    assert state["attempt_trace"][1]["error"] is None
    assert state["row_count"] > 0


def test_zero_row_sanity_retry(temp_duckdb, temp_introspector, temp_audit_logger):
    llm = _MockLLM(
        [
            '{"intent": "lookup", "relevant_tables": ["orders"], "is_followup": false}',
            "SELECT order_id, total_amount FROM orders WHERE status = 'PAID_NONEXISTENT'",
            "SELECT order_id, total_amount FROM orders WHERE status = 'paid'",
            '{"summary": "Found paid orders.", "chart_spec": null}',
        ]
    )

    state = run_archon_query(
        "Show paid orders",
        llm=llm,
        connector=temp_duckdb,
        introspector=temp_introspector,
        audit_logger=temp_audit_logger,
    )

    assert state["status"] == "succeeded"
    assert state["attempts"] == 2
    assert state["row_count"] > 0
