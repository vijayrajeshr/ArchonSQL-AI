"""Custom exceptions for Archon SQL."""


class ArchonError(Exception):
    """Base exception for Archon SQL."""


class GuardrailError(ArchonError):
    """Raised when SQL fails AST safety, allowlist, or schema guardrails."""


class ExecutionError(ArchonError):
    """Raised when database execution fails or times out."""


class BudgetExceededError(ArchonError):
    """Raised when per-query LLM call budget is exhausted."""
