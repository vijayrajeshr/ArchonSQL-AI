"""Intent classification & table/column pruning."""

from __future__ import annotations

from typing import Any

from src.agents.state import ArchonState
from src.db.introspector import SchemaIntrospector
from src.llm.client import LLMClient, extract_json_block, load_prompt


def plan_query(
    state: ArchonState,
    llm: LLMClient,
    introspector: SchemaIntrospector,
) -> dict[str, Any]:
    """Classify intent and prune schema to relevant tables."""
    all_tables = introspector.get_allowed_table_names()
    full_schema = introspector.format_schema_for_prompt()

    if state.get("llm_calls", 0) >= state.get("max_llm_calls", 6):
        return {
            "status": "failed",
            "last_error": "LLM call budget exceeded before planning.",
            "remediation_hint": "Increase MAX_LLM_CALLS_PER_QUERY or simplify the question.",
        }

    system_prompt = load_prompt("planner")
    history_text = ""
    if state.get("chat_history"):
        recent = state["chat_history"][-4:]
        history_text = "\n".join(
            f"{m.get('role', 'user')}: {m.get('content', '')}" for m in recent
        )

    user_prompt = (
        f"Question: {state['question']}\n"
        f"Previous SQL: {state.get('prev_sql') or 'None'}\n"
        f"Recent Chat History:\n{history_text or 'None'}\n\n"
        f"Available Schema:\n{full_schema}"
    )

    llm_calls = state.get("llm_calls", 0) + 1
    try:
        raw = llm.invoke(system_prompt, user_prompt)
        parsed = extract_json_block(raw)
        intent = str(parsed.get("intent", "aggregation"))
        relevant = [
            t for t in parsed.get("relevant_tables", all_tables) if t in all_tables
        ]
        if not relevant:
            relevant = all_tables
    except Exception:
        intent = "aggregation"
        relevant = all_tables

    pruned_schema = introspector.format_schema_for_prompt(table_filter=relevant)
    return {
        "intent": intent,
        "relevant_tables": relevant,
        "allowed_tables": all_tables,
        "schema_context": pruned_schema,
        "llm_calls": llm_calls,
    }
