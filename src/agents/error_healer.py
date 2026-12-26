"""Error classifier + 0-row sanity checker + patch builder."""

from __future__ import annotations

from typing import Any

from src.agents.state import ArchonState
from src.llm.client import LLMClient, extract_sql_block, load_prompt


def heal_sql(state: ArchonState, llm: LLMClient) -> dict[str, Any]:
    """Repair failed SQL using exact error/diagnostic and schema context."""
    if state.get("llm_calls", 0) >= state.get("max_llm_calls", 6):
        return {
            "status": "failed",
            "last_error": state.get("last_error") or "LLM call budget exceeded.",
            "remediation_hint": "Reached MAX_LLM_CALLS_PER_QUERY. Try rephrasing your question.",
        }

    error_type = state.get("last_error_type", "execution")
    error_msg = state.get("last_error") or "Unknown error"
    if error_type == "empty_result":
        error_msg = (
            "Query executed successfully but returned 0 rows. "
            "Check date range format, string filter casing (e.g. 'paid', 'Electronics'), "
            "or overly restrictive WHERE conditions."
        )

    system_prompt = load_prompt("sql_heal")
    user_prompt = (
        f"Target Dialect: {state.get('dialect', 'duckdb')}\n"
        f"Question: {state['question']}\n"
        f"Failed SQL:\n{state.get('current_sql', '')}\n\n"
        f"Error / Diagnostic ({error_type}):\n{error_msg}\n\n"
        f"Schema:\n{state.get('schema_context', '')}"
    )

    raw = llm.invoke(system_prompt, user_prompt)
    repaired_sql = extract_sql_block(raw)
    return {
        "current_sql": repaired_sql,
        "llm_calls": state.get("llm_calls", 0) + 1,
        "empty_retried": state.get("empty_retried", False)
        or (error_type == "empty_result"),
    }
