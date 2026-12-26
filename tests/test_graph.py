"""End-to-end LangGraph workflow tests."""

import sqlite3

from src.agents.graph import run_archon_query


class _StaticLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]


def test_end_to_end_blocked_query_exhausts_budget(
    temp_duckdb, temp_introspector, temp_audit_logger
):
    llm = _StaticLLM(
        [
            '{"intent": "lookup", "relevant_tables": ["orders"], "is_followup": false}',
            "DROP TABLE orders;",
            "DROP TABLE orders;",
            "DROP TABLE orders;",
            "DROP TABLE orders;",
        ]
    )

    state = run_archon_query(
        "Drop orders table",
        max_heal_attempts=2,
        llm=llm,
        connector=temp_duckdb,
        introspector=temp_introspector,
        audit_logger=temp_audit_logger,
    )

    assert state["status"] == "blocked"
    assert state["remediation_hint"] is not None

    # Verify audit log recorded the blocked run
    conn = sqlite3.connect(temp_audit_logger.db_path)
    row = conn.execute(
        "SELECT status, attempts FROM query_runs WHERE run_id = ?",
        (state["run_id"],),
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[0] == "blocked"
