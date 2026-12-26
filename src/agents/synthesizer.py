"""Executive narrative + Plotly chart_spec generator."""

from __future__ import annotations

from typing import Any

from src.agents.state import ArchonState
from src.llm.client import LLMClient, extract_json_block, load_prompt


def synthesize_answer(state: ArchonState, llm: LLMClient) -> dict[str, Any]:
    """Produce executive summary and optional Plotly chart_spec."""
    rows = state.get("rows", [])
    if not rows:
        return {
            "summary": "No matching records found for your query.",
            "chart_spec": None,
        }

    if state.get("llm_calls", 0) >= state.get("max_llm_calls", 6):
        return {
            "summary": f"Query succeeded with {len(rows)} row(s) returned.",
            "chart_spec": None,
        }

    system_prompt = load_prompt("synthesize")
    sample_rows = rows[:20]
    user_prompt = (
        f"Question: {state['question']}\n"
        f"Executed SQL: {state.get('final_sql', '')}\n"
        f"Columns: {state.get('columns', [])}\n"
        f"Total Row Count: {state.get('row_count', len(rows))}\n"
        f"Sample Rows (up to 20): {sample_rows}"
    )

    llm_calls = state.get("llm_calls", 0) + 1
    try:
        raw = llm.invoke(system_prompt, user_prompt)
        parsed = extract_json_block(raw)
        summary = str(parsed.get("summary") or f"Returned {len(rows)} row(s).")
        chart_spec = parsed.get("chart_spec")
    except Exception:
        summary = f"Query succeeded and returned {len(rows)} row(s)."
        chart_spec = None

    return {
        "summary": summary,
        "chart_spec": chart_spec,
        "llm_calls": llm_calls,
    }
