"""Paginated dataframe + CSV/JSON download."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def render_results_table(
    rows: list[dict[str, Any]],
    row_count: int,
    execution_ms: int,
    key_prefix: str,
) -> None:
    """Render paginated dataframe with row count, execution time, and downloads."""
    col1, col2 = st.columns(2)
    col1.metric("Rows Returned", row_count)
    col2.metric("Execution Time", f"{execution_ms} ms")

    if not rows:
        st.info("No matching records found.")
        return

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    dl1, dl2 = st.columns(2)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    json_bytes = df.to_json(orient="records", indent=2).encode("utf-8")

    dl1.download_button(
        label="⬇️ Download CSV",
        data=csv_bytes,
        file_name=f"archon_results_{key_prefix}.csv",
        mime="text/csv",
        key=f"csv_{key_prefix}",
    )
    dl2.download_button(
        label="⬇️ Download JSON",
        data=json_bytes,
        file_name=f"archon_results_{key_prefix}.json",
        mime="application/json",
        key=f"json_{key_prefix}",
    )
