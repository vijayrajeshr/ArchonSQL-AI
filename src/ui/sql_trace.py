"""Collapsible self-healing timeline + side-by-side SQL diff."""

from __future__ import annotations

from typing import Any

import streamlit as st


def render_sql_trace(
    final_sql: str | None,
    attempt_trace: list[dict[str, Any]],
) -> None:
    """Render final SQL and collapsible self-healing attempt timeline."""
    if final_sql:
        st.markdown("**Final Executed SQL**")
        st.code(final_sql, language="sql")

    if not attempt_trace:
        return

    with st.expander(f"Self-Healing Timeline ({len(attempt_trace)} attempt(s))", expanded=False):
        for item in attempt_trace:
            attempt_no = item.get("attempt", "?")
            err = item.get("error")
            dur = item.get("duration_ms", 0)
            badge = "✅ Succeeded" if err is None else "❌ Failed"
            st.markdown(f"**Attempt {attempt_no}** — {badge} (`{dur} ms`)")
            if err:
                st.error(err)
            st.code(item.get("sql", ""), language="sql")

        if len(attempt_trace) >= 2:
            st.markdown("**Side-by-Side SQL Diff (First vs Final Attempt)**")
            c1, c2 = st.columns(2)
            with c1:
                st.caption("Attempt 1")
                st.code(attempt_trace[0].get("sql", ""), language="sql")
            with c2:
                st.caption(f"Attempt {attempt_trace[-1].get('attempt')}")
                st.code(attempt_trace[-1].get("sql", ""), language="sql")
