"""Latency, token count, LLM call counter, and retry metrics."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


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
