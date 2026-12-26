"""Streamlit entrypoint & page layout for Archon SQL."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path when launched via `streamlit run src/app.py`
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

from src.ui.chat_panel import render_chat_panel
from src.ui.sidebar import render_sidebar


def main() -> None:
    st.set_page_config(
        page_title="Archon SQL — Self-Healing Analytics Copilot",
        page_icon="⚡",
        layout="wide",
    )
    sidebar_cfg = render_sidebar()
    st.header("Archon SQL Copilot")
    render_chat_panel(sidebar_cfg)


if __name__ == "__main__":
    main()
