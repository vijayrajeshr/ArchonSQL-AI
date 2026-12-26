"""TypedDict workflow state for Archon SQL."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class AttemptRecord(TypedDict):
    attempt: int
    sql: str
    error: str | None
    duration_ms: int


class ArchonState(TypedDict, total=False):
    run_id: str
    status: Literal["running", "succeeded", "failed", "blocked"]
    question: str
    dialect: str
    max_rows: int
    max_heal_attempts: int
    retry_on_empty_result: bool
    max_llm_calls: int
    chat_history: list[dict[str, str]]
    prev_sql: str | None

    # Planner outputs
    intent: str
    relevant_tables: list[str]
    schema_context: str
    allowed_tables: list[str]

    # SQL generation & execution
    current_sql: str
    final_sql: str | None
    last_error: str | None
    last_error_type: Literal["none", "guardrail", "execution", "empty_result"]
    empty_retried: bool

    # Counters & trace
    attempts: int
    llm_calls: int
    attempt_trace: list[AttemptRecord]
    logs: list[str]
    input_tokens: int
    output_tokens: int
    total_tokens: int
    total_llm_ms: int

    # Results
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    execution_ms: int

    # Synthesis
    summary: str
    chart_spec: dict[str, Any] | None
    remediation_hint: str | None
