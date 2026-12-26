"""Provider-agnostic LLM wrapper (Gemini / OpenAI / compatible)."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from langchain_core.messages import HumanMessage, SystemMessage

from config.settings import get_settings

_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def load_prompt(name: str) -> str:
    """Load a markdown prompt template from src/llm/prompts/."""
    path = _PROMPTS_DIR / f"{name}.md"
    return path.read_text(encoding="utf-8")


def extract_json_block(text: str) -> dict[str, Any]:
    """Extract a JSON object from an LLM response."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)
    return json.loads(cleaned)


def extract_sql_block(text: str) -> str:
    """Extract raw SQL from an LLM response."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:sql)?\s*(.*?)\s*```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


@dataclass
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    tokens_per_sec: float = 0.0


class LLMClient:
    """Thin provider-agnostic wrapper around LangChain chat models."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._model = self._build_model()
        self.last_usage = LLMUsage()

    def _build_model(self) -> Any:
        provider = self.settings.llm_provider
        if provider == "openrouter":
            from langchain_openrouter import ChatOpenRouter

            return ChatOpenRouter(
                model=self.settings.model_name,
                api_key=self.settings.openrouter_api_key or None,
                temperature=0.7,
            )
        if provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=self.settings.model_name,
                google_api_key=self.settings.gemini_api_key or None,
                temperature=0.0,
            )
        if provider in ("openai", "openai_compatible"):
            from langchain_openai import ChatOpenAI

            kwargs: dict[str, Any] = {
                "model": self.settings.model_name,
                "api_key": self.settings.openai_api_key or "not-needed",
                "temperature": 0.0,
            }
            if self.settings.openai_base_url:
                kwargs["base_url"] = self.settings.openai_base_url
            return ChatOpenAI(**kwargs)
        raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")

    def invoke(
        self,
        system_prompt: str,
        user_prompt: str,
        stream_callback: Callable[[int, float], None] | None = None,
    ) -> str:
        """Invoke the configured chat model (streaming when supported) and return string content."""
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        t0 = time.perf_counter()
        chunks_text: list[str] = []
        usage_meta: dict[str, Any] = {}
        est_out_tokens = 0

        if hasattr(self._model, "stream"):
            try:
                for chunk in self._model.stream(messages):
                    c = getattr(chunk, "content", "")
                    if isinstance(c, list):
                        text = "".join(
                            part.get("text", "") if isinstance(part, dict) else str(part)
                            for part in c
                        )
                    else:
                        text = str(c or "")
                    if text:
                        chunks_text.append(text)
                        est_out_tokens += max(1, len(text) // 4)
                    chunk_usage = getattr(chunk, "usage_metadata", None)
                    if chunk_usage:
                        usage_meta = dict(chunk_usage)
                    if stream_callback:
                        elapsed_ms = int((time.perf_counter() - t0) * 1000)
                        live_out = int(usage_meta.get("output_tokens", 0) or est_out_tokens)
                        live_tps = (
                            round(live_out / (elapsed_ms / 1000.0), 1)
                            if elapsed_ms > 0 and live_out > 0
                            else 0.0
                        )
                        stream_callback(elapsed_ms, live_tps)
                content_str = "".join(chunks_text)
            except Exception:
                response = self._model.invoke(messages)
                usage_meta = dict(getattr(response, "usage_metadata", None) or {})
                raw_c = response.content
                content_str = (
                    "".join(
                        part.get("text", "") if isinstance(part, dict) else str(part)
                        for part in raw_c
                    )
                    if isinstance(raw_c, list)
                    else str(raw_c)
                )
        else:
            response = self._model.invoke(messages)
            usage_meta = dict(getattr(response, "usage_metadata", None) or {})
            raw_c = response.content
            content_str = (
                "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in raw_c
                )
                if isinstance(raw_c, list)
                else str(raw_c)
            )

        dur_ms = int((time.perf_counter() - t0) * 1000)
        in_tok = int(usage_meta.get("input_tokens", 0) or 0)
        out_tok = int(usage_meta.get("output_tokens", 0) or est_out_tokens)
        tot_tok = int(usage_meta.get("total_tokens", in_tok + out_tok) or (in_tok + out_tok))
        tps = round(out_tok / (dur_ms / 1000.0), 1) if dur_ms > 0 and out_tok > 0 else 0.0
        self.last_usage = LLMUsage(
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            duration_ms=dur_ms,
            tokens_per_sec=tps,
        )
        return content_str


def get_llm_client() -> LLMClient:
    """Create a fresh LLMClient from current settings."""
    return LLMClient()
