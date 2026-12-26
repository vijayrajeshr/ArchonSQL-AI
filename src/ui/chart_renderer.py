"""Plotly dynamic chart rendering from chart_spec."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st


def render_chart(rows: list[dict[str, Any]], chart_spec: dict[str, Any] | None) -> None:
    """Render an interactive Plotly chart from chart_spec, or show a fallback note."""
    if not rows:
        st.info("No rows returned to visualize.")
        return
    if not chart_spec:
        st.info("Data is non-chartable or no chart specification was generated.")
        return

    df = pd.DataFrame(rows)
    chart_type = str(chart_spec.get("type", "bar")).lower()
    title = chart_spec.get("title") or "Query Results"
    x_col = chart_spec.get("x")
    y_col = chart_spec.get("y")

    if x_col not in df.columns or y_col not in df.columns:
        st.info("Chart columns not present in result set; showing data table instead.")
        return

    try:
        if chart_type == "line":
            fig = px.line(df, x=x_col, y=y_col, title=title, markers=True)
        elif chart_type == "pie":
            fig = px.pie(df, names=x_col, values=y_col, title=title)
        elif chart_type == "scatter":
            fig = px.scatter(df, x=x_col, y=y_col, title=title)
        else:
            fig = px.bar(df, x=x_col, y=y_col, title=title)

        st.plotly_chart(fig, use_container_width=True)
    except Exception as exc:
        st.warning(f"Could not render chart: {exc}")
