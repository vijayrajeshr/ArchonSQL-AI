"""Left sidebar: DB selector, schema tree, retry/row controls, quick prompts."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config.settings import get_settings
from src.db.connector import DatabaseConnector
from src.db.introspector import SchemaIntrospector, clear_schema_cache

SAMPLE_PROMPTS = [
    "Top 5 product categories by net revenue in Q4 2026",
    "Show monthly paid revenue trend for 2026",
    "Which Enterprise customers have the highest total spend?",
    "Compare order counts and revenue by order status",
]


def render_sidebar() -> dict[str, Any]:
    """Render sidebar controls and return selected configuration."""
    settings = get_settings()

    with st.sidebar:
        st.title("⚡ Archon SQL")
        st.caption("Self-Healing Local Analytics Copilot")

        dialect = st.selectbox(
            "Database Dialect",
            options=["duckdb", "sqlite", "postgresql"],
            index=["duckdb", "sqlite", "postgresql"].index(settings.db_dialect),
        )

        db_path = settings.database_path
        if dialect == "sqlite" and db_path.endswith(".duckdb"):
            db_path = "data/archon.db"

        connector = DatabaseConnector(dialect=dialect, database_path=db_path)
        healthy = connector.health_check()
        status_dot = "🟢 Connected" if healthy else "🔴 Disconnected"
        st.markdown(f"**Status:** {status_dot} (`{dialect}`)")

        st.divider()
        st.subheader("Controls")
        max_heal_attempts = st.slider(
            "Max Self-Heal Retries",
            min_value=1,
            max_value=5,
            value=min(max(settings.max_heal_attempts, 1), 5),
        )
        max_rows = st.slider(
            "Row Display Limit",
            min_value=50,
            max_value=1000,
            value=min(max(settings.max_result_rows, 50), 1000),
            step=50,
        )
        show_sql_trace = st.toggle("Show SQL Trace", value=True)
        show_live_logs = st.toggle("Show Live Logs", value=True)

        st.divider()
        col_title, col_btn = st.columns([3, 1])
        with col_title:
            st.subheader("Schema Explorer")
        with col_btn:
            if st.button("🔄", help="Refresh Schema Cache"):
                clear_schema_cache()
                st.rerun()

        if healthy:
            introspector = SchemaIntrospector(connector)
            try:
                tables = introspector.get_schema()
                for tbl in tables:
                    with st.expander(f"📋 {tbl.name}", expanded=False):
                        for col in tbl.columns:
                            badges = []
                            if col.is_pk:
                                badges.append("`PK`")
                            if col.fk_target:
                                badges.append(f"`FK→{col.fk_target}`")
                            badge_str = " ".join(badges)
                            st.markdown(
                                f"- **{col.name}** `{col.data_type}` {badge_str}"
                            )
            except Exception as exc:
                st.warning(f"Schema introspection error: {exc}")

        st.divider()
        st.subheader("Sample Prompts")
        selected_prompt: str | None = None
        for idx, prompt in enumerate(SAMPLE_PROMPTS):
            if st.button(prompt, key=f"sample_prompt_{idx}", use_container_width=True):
                selected_prompt = prompt

    return {
        "dialect": dialect,
        "database_path": db_path,
        "max_heal_attempts": max_heal_attempts,
        "max_rows": max_rows,
        "show_sql_trace": show_sql_trace,
        "show_live_logs": show_live_logs,
        "selected_prompt": selected_prompt,
    }
