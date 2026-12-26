"""Message stream, live status badges, multi-turn state."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.agents.graph import run_archon_query
from src.core.telemetry import format_compact_tokens, get_diagnostic_logger
from src.db.connector import DatabaseConnector
from src.ui.chart_renderer import render_chart
from src.ui.results_table import render_results_table
from src.ui.sql_trace import render_sql_trace


@st.cache_resource
def _get_cached_logger():
    return get_diagnostic_logger()


def _render_diagnostics(payload: dict[str, Any], show_live_logs: bool) -> None:
    """Render token/speed metrics and toggleable live diagnostic log."""
    in_tok = payload.get("input_tokens", 0)
    out_tok = payload.get("output_tokens", 0)
    tot_tok = payload.get("total_tokens", 0)
    llm_ms = payload.get("total_llm_ms", 0)
    tps = round(out_tok / (llm_ms / 1000.0), 1) if llm_ms > 0 and out_tok > 0 else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Tokens", format_compact_tokens(tot_tok))
    m2.metric(
        "In / Out",
        f"{format_compact_tokens(in_tok)} / {format_compact_tokens(out_tok)}",
    )
    m3.metric("Speed", f"{tps} tok/s")
    m4.metric("LLM Latency", f"{llm_ms} ms")

    if show_live_logs and payload.get("logs"):
        with st.expander("Live Diagnostic Log", expanded=False):
            st.code("\n".join(payload["logs"]), language="text")


def _render_assistant_payload(
    payload: dict[str, Any],
    show_sql_trace: bool,
    show_live_logs: bool,
    idx: int,
) -> None:
    status = payload.get("status", "failed")
    if status == "succeeded":
        tabs = ["Answer", "Chart", "Data"]
        if show_sql_trace:
            tabs.append("SQL Trace")
        tab_objs = st.tabs(tabs)

        with tab_objs[0]:
            st.markdown(payload.get("summary", ""))
            m1, m2, m3 = st.columns(3)
            m1.metric("Rows", payload.get("row_count", 0))
            m2.metric("Attempts", payload.get("attempts", 1))
            m3.metric("LLM Calls", payload.get("llm_calls", 0))
            _render_diagnostics(payload, show_live_logs)

        with tab_objs[1]:
            render_chart(payload.get("rows", []), payload.get("chart_spec"))

        with tab_objs[2]:
            render_results_table(
                rows=payload.get("rows", []),
                row_count=payload.get("row_count", 0),
                execution_ms=payload.get("execution_ms", 0),
                key_prefix=f"msg_{idx}",
            )

        if show_sql_trace and len(tab_objs) > 3:
            with tab_objs[3]:
                render_sql_trace(
                    final_sql=payload.get("final_sql"),
                    attempt_trace=payload.get("attempt_trace", []),
                )
    else:
        st.error(payload.get("summary", f"Query {status}."))
        if payload.get("remediation_hint"):
            st.info(f"💡 **Remediation Hint:** {payload['remediation_hint']}")
        _render_diagnostics(payload, show_live_logs)
        if show_sql_trace and payload.get("attempt_trace"):
            render_sql_trace(
                final_sql=payload.get("final_sql"),
                attempt_trace=payload.get("attempt_trace", []),
            )


def render_chat_panel(sidebar_cfg: dict[str, Any]) -> None:
    """Render persistent multi-turn chat thread and handle new questions."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "prev_sql" not in st.session_state:
        st.session_state.prev_sql = None

    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            if msg["role"] == "user":
                st.markdown(msg["content"])
            else:
                _render_assistant_payload(
                    msg["payload"],
                    show_sql_trace=sidebar_cfg["show_sql_trace"],
                    show_live_logs=sidebar_cfg["show_live_logs"],
                    idx=idx,
                )

    prompt = st.chat_input("Ask a question about your analytics data...")
    if not prompt and sidebar_cfg.get("selected_prompt"):
        prompt = sidebar_cfg["selected_prompt"]

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            live_logs: list[str] = []
            log_placeholder = None
            if sidebar_cfg["show_live_logs"]:
                with st.expander("Live Diagnostic Log", expanded=True):
                    log_placeholder = st.empty()
                    log_placeholder.code("Initializing Archon SQL pipeline...", language="text")

            with st.status("Running Archon SQL...", expanded=True) as status_box:
                def _on_status(step_msg: str) -> None:
                    status_box.update(label=step_msg, state="running")

                def _on_log(line: str) -> None:
                    live_logs.append(line)
                    if log_placeholder is not None:
                        log_placeholder.code("\n".join(live_logs), language="text")

                connector = DatabaseConnector(
                    dialect=sidebar_cfg["dialect"],
                    database_path=sidebar_cfg["database_path"],
                )
                history = [
                    {"role": m["role"], "content": m.get("content", "")}
                    for m in st.session_state.messages[:-1]
                    if m["role"] == "user"
                ]
                result = run_archon_query(
                    question=prompt,
                    dialect=sidebar_cfg["dialect"],
                    max_rows=sidebar_cfg["max_rows"],
                    max_heal_attempts=sidebar_cfg["max_heal_attempts"],
                    chat_history=history,
                    prev_sql=st.session_state.prev_sql,
                    status_callback=_on_status,
                    log_callback=_on_log,
                    diagnostic_logger=_get_cached_logger(),
                    connector=connector,
                )
                final_state_label = (
                    "Complete" if result.get("status") == "succeeded" else "Finished with issues"
                )
                status_box.update(label=final_state_label, state="complete", expanded=False)

            if result.get("final_sql"):
                st.session_state.prev_sql = result["final_sql"]

            idx = len(st.session_state.messages)
            _render_assistant_payload(
                result,
                show_sql_trace=sidebar_cfg["show_sql_trace"],
                show_live_logs=sidebar_cfg["show_live_logs"],
                idx=idx,
            )
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": result.get("summary", ""),
                    "payload": result,
                }
            )
