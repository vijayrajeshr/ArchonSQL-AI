"""LangGraph self-healing orchestrator."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable

from langgraph.graph import END, StateGraph

from config.settings import get_settings
from src.agents.error_healer import heal_sql
from src.agents.planner import plan_query
from src.agents.sql_generator import generate_sql
from src.agents.state import ArchonState, AttemptRecord
from src.agents.synthesizer import synthesize_answer
from src.core.exceptions import ExecutionError, GuardrailError
from src.core.guardrails import validate_sql
from src.core.telemetry import format_log_line, get_diagnostic_logger
from src.db.connector import DatabaseConnector
from src.db.introspector import SchemaIntrospector
from src.db.query_log import AuditLogger
from src.llm.client import LLMClient, get_llm_client


def build_archon_graph(
    *,
    llm: LLMClient | None = None,
    connector: DatabaseConnector | None = None,
    introspector: SchemaIntrospector | None = None,
    audit_logger: AuditLogger | None = None,
    status_callback: Callable[[str], None] | None = None,
    log_callback: Callable[[str], None] | None = None,
    diagnostic_logger: Any | None = None,
) -> Any:
    """Build and compile the LangGraph self-healing SQL workflow."""
    settings = get_settings()
    llm_client = llm or get_llm_client()
    db_conn = connector or DatabaseConnector()
    db_intro = introspector or SchemaIntrospector(db_conn)
    auditor = audit_logger or AuditLogger()
    diag_logger = diagnostic_logger or get_diagnostic_logger()

    def _notify(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    def _emit_log(logs: list[str], stage: str, message: str) -> None:
        line = format_log_line(stage, message)
        logs.append(line)
        diag_logger.info(line)
        if log_callback:
            log_callback(line)

    def _collect_usage(state: ArchonState, step_name: str, logs: list[str]) -> dict[str, Any]:
        usage = getattr(llm_client, "last_usage", None)
        if usage is None:
            return {"logs": logs}
        in_t = state.get("input_tokens", 0) + usage.input_tokens
        out_t = state.get("output_tokens", 0) + usage.output_tokens
        tot_t = state.get("total_tokens", 0) + usage.total_tokens
        tot_ms = state.get("total_llm_ms", 0) + usage.duration_ms
        _emit_log(
            logs,
            step_name,
            f"{usage.duration_ms} ms | tokens: {usage.input_tokens} in / {usage.output_tokens} out ({usage.tokens_per_sec} tok/s)",
        )
        return {
            "logs": logs,
            "input_tokens": in_t,
            "output_tokens": out_t,
            "total_tokens": tot_t,
            "total_llm_ms": tot_ms,
        }

    def node_plan(state: ArchonState) -> dict[str, Any]:
        _notify("Planning...")
        logs = list(state.get("logs", []))
        res = plan_query(state, llm_client, db_intro)
        _emit_log(
            logs,
            "PLAN",
            f"intent={res.get('intent')} | tables={res.get('relevant_tables')} | allowed={res.get('allowed_tables')}",
        )
        res.update(_collect_usage(state, "PLAN_LLM", logs))
        return res

    def node_generate(state: ArchonState) -> dict[str, Any]:
        if state.get("status") == "failed":
            return {}
        _notify("Generating SQL...")
        logs = list(state.get("logs", []))
        res = generate_sql(state, llm_client)
        res.update(_collect_usage(state, "GENERATE_LLM", logs))
        return res

    def node_validate_and_execute(state: ArchonState) -> dict[str, Any]:
        if state.get("status") == "failed":
            return {}

        attempt_num = state.get("attempts", 0) + 1
        sql = state.get("current_sql", "")
        trace = list(state.get("attempt_trace", []))
        logs = list(state.get("logs", []))
        t0 = time.perf_counter()

        _notify("Validating AST...")
        try:
            guard_res = validate_sql(
                sql=sql,
                dialect=state.get("dialect", settings.db_dialect),
                allowed_tables=state.get("allowed_tables")
                or db_intro.get_allowed_table_names(),
                blocked_schemas=settings.blocked_schemas_set,
                max_rows=state.get("max_rows", settings.max_result_rows),
                masked_columns=settings.masked_columns_set,
            )
        except GuardrailError as exc:
            dur = int((time.perf_counter() - t0) * 1000)
            _emit_log(logs, "ERROR", f"Attempt {attempt_num} GuardrailError ({dur} ms): {exc}")
            trace.append(
                AttemptRecord(
                    attempt=attempt_num,
                    sql=sql,
                    error=str(exc),
                    duration_ms=dur,
                )
            )
            return {
                "attempts": attempt_num,
                "attempt_trace": trace,
                "logs": logs,
                "last_error": str(exc),
                "last_error_type": "guardrail",
            }

        _notify("Executing...")
        try:
            res = db_conn.execute(
                guard_res.sql,
                masked_cols=guard_res.masked_columns_applied,
            )
        except ExecutionError as exc:
            dur = int((time.perf_counter() - t0) * 1000)
            _emit_log(logs, "ERROR", f"Attempt {attempt_num} ExecutionError ({dur} ms): {exc}")
            trace.append(
                AttemptRecord(
                    attempt=attempt_num,
                    sql=guard_res.sql,
                    error=str(exc),
                    duration_ms=dur,
                )
            )
            return {
                "current_sql": guard_res.sql,
                "attempts": attempt_num,
                "attempt_trace": trace,
                "logs": logs,
                "last_error": str(exc),
                "last_error_type": "execution",
            }

        _emit_log(logs, "SQL_EXEC", f"Attempt {attempt_num} succeeded: {res.row_count} row(s) in {res.execution_ms} ms")

        trace.append(
            AttemptRecord(
                attempt=attempt_num,
                sql=guard_res.sql,
                error=None,
                duration_ms=res.execution_ms,
            )
        )

        # Optional 0-row sanity check
        if (
            res.row_count == 0
            and state.get("retry_on_empty_result", True)
            and not state.get("empty_retried", False)
            and attempt_num <= state.get("max_heal_attempts", settings.max_heal_attempts)
            and state.get("llm_calls", 0) < state.get("max_llm_calls", settings.max_llm_calls_per_query)
        ):
            return {
                "current_sql": guard_res.sql,
                "final_sql": guard_res.sql,
                "attempts": attempt_num,
                "attempt_trace": trace,
                "columns": res.columns,
                "rows": res.rows,
                "row_count": res.row_count,
                "execution_ms": res.execution_ms,
                "last_error": "Query returned 0 rows.",
                "last_error_type": "empty_result",
            }

        return {
            "status": "succeeded",
            "current_sql": guard_res.sql,
            "final_sql": guard_res.sql,
            "attempts": attempt_num,
            "attempt_trace": trace,
            "logs": logs,
            "columns": res.columns,
            "rows": res.rows,
            "row_count": res.row_count,
            "execution_ms": res.execution_ms,
            "last_error": None,
            "last_error_type": "none",
        }

    def node_heal(state: ArchonState) -> dict[str, Any]:
        attempt_num = state.get("attempts", 1)
        max_heal = state.get("max_heal_attempts", settings.max_heal_attempts)
        _notify(f"Self-Healing (Attempt {attempt_num}/{max_heal})...")
        logs = list(state.get("logs", []))
        _emit_log(logs, "SQL_RETRY", f"Attempt {attempt_num}/{max_heal} | error={state.get('last_error')}")
        res = heal_sql(state, llm_client)
        res.update(_collect_usage(state, "HEAL_LLM", logs))
        return res

    def node_synthesize(state: ArchonState) -> dict[str, Any]:
        _notify("Synthesizing Answer...")
        logs = list(state.get("logs", []))
        res = synthesize_answer(state, llm_client)
        res.update(_collect_usage(state, "SYNTHESIZE_LLM", logs))
        return res

    def node_finalize_failure(state: ArchonState) -> dict[str, Any]:
        err_type = state.get("last_error_type", "execution")
        status = "blocked" if err_type == "guardrail" else "failed"
        hint = state.get("remediation_hint")
        if not hint:
            if status == "blocked":
                hint = (
                    "The query was blocked by SQL safety guardrails. "
                    "Ensure you are only requesting read-only analytics on allowed tables."
                )
            else:
                hint = (
                    "The query could not be resolved within the retry/LLM budget. "
                    "Try rephrasing your question or specifying exact table/column names."
                )
        return {
            "status": status,
            "remediation_hint": hint,
            "summary": f"Query {status}: {state.get('last_error') or 'Unknown error'}",
        }

    def node_audit_log(state: ArchonState) -> dict[str, Any]:
        auditor.log_run(
            run_id=state["run_id"],
            question=state["question"],
            dialect=state.get("dialect", settings.db_dialect),
            final_sql=state.get("final_sql") or state.get("current_sql"),
            status=state.get("status", "failed"),
            attempts=state.get("attempts", 0),
            llm_calls=state.get("llm_calls", 0),
            row_count=state.get("row_count", 0),
            execution_ms=state.get("execution_ms", 0),
        )
        return {}

    def route_after_execute(state: ArchonState) -> str:
        if state.get("status") == "succeeded":
            return "synthesize"
        if state.get("status") == "failed":
            return "finalize_failure"

        err_type = state.get("last_error_type", "none")
        if err_type == "none":
            return "synthesize"

        attempts = state.get("attempts", 0)
        max_heal = state.get("max_heal_attempts", settings.max_heal_attempts)
        llm_calls = state.get("llm_calls", 0)
        max_llm = state.get("max_llm_calls", settings.max_llm_calls_per_query)

        if attempts <= max_heal and llm_calls < max_llm:
            return "heal"
        return "finalize_failure"

    graph = StateGraph(ArchonState)
    graph.add_node("plan", node_plan)
    graph.add_node("generate", node_generate)
    graph.add_node("validate_and_execute", node_validate_and_execute)
    graph.add_node("heal", node_heal)
    graph.add_node("synthesize", node_synthesize)
    graph.add_node("finalize_failure", node_finalize_failure)
    graph.add_node("audit_log", node_audit_log)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "generate")
    graph.add_edge("generate", "validate_and_execute")
    graph.add_conditional_edges(
        "validate_and_execute",
        route_after_execute,
        {
            "synthesize": "synthesize",
            "heal": "heal",
            "finalize_failure": "finalize_failure",
        },
    )
    graph.add_edge("heal", "validate_and_execute")
    graph.add_edge("synthesize", "audit_log")
    graph.add_edge("finalize_failure", "audit_log")
    graph.add_edge("audit_log", END)

    return graph.compile()


def run_archon_query(
    question: str,
    *,
    dialect: str | None = None,
    max_rows: int | None = None,
    max_heal_attempts: int | None = None,
    chat_history: list[dict[str, str]] | None = None,
    prev_sql: str | None = None,
    status_callback: Callable[[str], None] | None = None,
    log_callback: Callable[[str], None] | None = None,
    diagnostic_logger: Any | None = None,
    llm: LLMClient | None = None,
    connector: DatabaseConnector | None = None,
    introspector: SchemaIntrospector | None = None,
    audit_logger: AuditLogger | None = None,
) -> ArchonState:
    """Execute an end-to-end Archon SQL query and return the final state."""
    settings = get_settings()
    app = build_archon_graph(
        llm=llm,
        connector=connector,
        introspector=introspector,
        audit_logger=audit_logger,
        status_callback=status_callback,
        log_callback=log_callback,
        diagnostic_logger=diagnostic_logger,
    )
    initial_state: ArchonState = {
        "run_id": str(uuid.uuid4()),
        "status": "running",
        "question": question,
        "dialect": dialect or settings.db_dialect,
        "max_rows": max_rows or settings.max_result_rows,
        "max_heal_attempts": (
            max_heal_attempts
            if max_heal_attempts is not None
            else settings.max_heal_attempts
        ),
        "retry_on_empty_result": settings.retry_on_empty_result,
        "max_llm_calls": settings.max_llm_calls_per_query,
        "chat_history": chat_history or [],
        "prev_sql": prev_sql,
        "attempts": 0,
        "llm_calls": 0,
        "attempt_trace": [],
        "logs": [],
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "total_llm_ms": 0,
        "empty_retried": False,
        "columns": [],
        "rows": [],
        "row_count": 0,
        "execution_ms": 0,
    }
    return app.invoke(initial_state)
