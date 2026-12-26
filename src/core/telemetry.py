"""Latency, token count, LLM call counter, retry metrics, and diagnostic logging."""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class QueryTelemetry:
    """Tracks per-query execution metrics."""

    start_time: float = field(default_factory=time.perf_counter)
    llm_calls: int = 0
    attempts: int = 0
    total_tokens: int = 0

    def record_llm_call(self, tokens: int = 0) -> None:
        self.llm_calls += 1
        self.total_tokens += tokens

    def record_attempt(self) -> None:
        self.attempts += 1

    @property
    def elapsed_ms(self) -> int:
        return int((time.perf_counter() - self.start_time) * 1000)


def format_compact_tokens(count: int) -> str:
    """Format token counts compactly (e.g., 3420 -> '3.4k') to prevent UI truncation."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}k"
    return str(count)


def format_log_line(stage: str, message: str) -> str:
    """Format a timestamped diagnostic log line."""
    ts = datetime.now().strftime("%H:%M:%S")
    return f"[{ts}] [{stage}] {message}"


def get_diagnostic_logger() -> logging.Logger:
    """Return a singleton stdout logger without duplicate handlers."""
    logger = logging.getLogger("archon_sql.diagnostics")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
