"""Dialect-aware SQL synthesis (DuckDB/SQLite/PostgreSQL)."""

from __future__ import annotations

from typing import Any

from src.agents.state import ArchonState
from src.llm.client import LLMClient, extract_sql_block, load_prompt


def generate_sql(state: ArchonState, llm: LLMClient) -> dict[str, Any]:
    """Generate initial dialect-aware read-only SQL."""
    if state.get("llm_calls", 0) >= state.get("max_llm_calls", 6):
        return {
            "status": "failed",
            "last_error": "LLM call budget exceeded before SQL generation.",
            "remediation_hint": "Increase MAX_LLM_CALLS_PER_QUERY or simplify the question.",
        }

    system_prompt = load_prompt("sql_generate")
    user_prompt = (
        f"Target Dialect: {state.get('dialect', 'duckdb')}\n"
        f"Max Result Rows: {state.get('max_rows', 500)}\n"
        f"Intent: {state.get('intent', 'aggregation')}\n"
        f"Question: {state['question']}\n"
        f"Previous SQL (if follow-up): {state.get('prev_sql') or 'None'}\n\n"
        f"Schema:\n{state.get('schema_context', '')}"
    )

    raw = llm.invoke(system_prompt, user_prompt)
    sql = extract_sql_block(raw)
    return {
        "current_sql": sql,
        "llm_calls": state.get("llm_calls", 0) + 1,
    }
